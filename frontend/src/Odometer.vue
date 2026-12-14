<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, ref, shallowRef, triggerRef, useId, watch} from 'vue';
import {locale} from './i18n';

const props = withDefaults(defineProps<{value: number; minimumDigits?: number; grouping?: boolean}>(), {
  minimumDigits: 1,
  grouping: true,
});
const root = ref<HTMLElement|null>(null);
const id = useId();
const amount = computed(() => Math.max(0, Math.min(Number.MAX_SAFE_INTEGER, Math.trunc(props.value) || 0)));
const formatter = computed(() => new Intl.NumberFormat(locale.value, {
  minimumIntegerDigits: props.minimumDigits, useGrouping: props.grouping ? undefined : false,
}));
const label = computed(() => formatter.value.format(amount.value));
const separator = computed(() => formatter.value.formatToParts(1000).find(part => part.type === 'group')?.value ?? '');
const fixedPlace = (place: number) => place < props.minimumDigits;

// DesignBookmark's spring-settle and count-width tokens.
const rollSpring = [280, 22] as const;
const widthSpring = [380, 22] as const;
const carryDelay = .07;
const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));

type Spring = {position: number; velocity: number; target: number};
type Wheel = {
  place: number;
  quotient: number;
  pending: number;
  delay: number;
  roll: Spring;
  width: Spring;
};
const spring = (position: number): Spring => ({position, velocity: 0, target: position});
const wheels = shallowRef<Wheel[]>([]);
let frame: number|undefined;
let lastFrame = 0;
let fontSize = 16;
let seen = false;
let observer: IntersectionObserver|undefined;
let motion: MediaQueryList|undefined;

function step(state: Spring, [stiffness, damping]: readonly [number, number], dt: number) {
  state.velocity += (-stiffness * (state.position - state.target) - damping * state.velocity) * dt;
  state.position += state.velocity * dt;
}

function settled(state: Spring) {
  return Math.abs(state.position - state.target) < .001 && Math.abs(state.velocity) < .01;
}

function advance(now: number) {
  frame = undefined;
  const dt = clamp((now - lastFrame) / 1000, 0, 1 / 30);
  lastFrame = now;

  for (const wheel of wheels.value) {
    wheel.delay = Math.max(0, wheel.delay - dt);
    if (!wheel.delay && wheel.pending !== wheel.quotient) {
      let travel = wheel.pending - wheel.quotient;
      // Skip full turns on large jumps so the visible digit stays in place.
      if (Math.abs(travel) > 25) travel = Math.sign(travel) * (15 + (Math.abs(travel) - 15) % 10);
      wheel.roll.target += travel;
      const distance = wheel.roll.target - wheel.roll.position;
      if (Math.abs(distance) > 25) {
        wheel.roll.position += 10 * Math.trunc((distance - Math.sign(distance) * 15) / 10);
      }
      wheel.width.target = Number(fixedPlace(wheel.place) || wheel.pending > 0);
      wheel.quotient = wheel.pending;
    }
    for (let substep = 0; substep < 4; substep++) {
      step(wheel.roll, rollSpring, dt / 4);
      step(wheel.width, widthSpring, dt / 4);
    }
  }

  if (wheels.value.every(wheel => !wheel.delay && settled(wheel.roll) && settled(wheel.width))) {
    wheels.value = [];
  } else {
    triggerRef(wheels);
    frame = requestAnimationFrame(advance);
  }
}

function rollTo(next: number, previous: number) {
  if (motion?.matches || next === previous) return;
  if (root.value) fontSize = parseFloat(getComputedStyle(root.value).fontSize);
  const length = Math.max(props.minimumDigits, wheels.value.length, String(Math.max(next, previous)).length);
  const existing = new Map(wheels.value.map(wheel => [wheel.place, wheel]));
  wheels.value = Array.from({length}, (_, index) => {
    const place = length - index - 1;
    const divisor = 10 ** place;
    const quotient = Math.floor(previous / divisor);
    const wheel = existing.get(place) ?? {
      place, quotient, pending: quotient, delay: 0,
      roll: spring(quotient % 10), width: spring(Number(fixedPlace(place) || quotient > 0)),
    };
    wheel.pending = Math.floor(next / divisor);
    wheel.delay = wheel.pending === wheel.quotient ? 0 : wheel.delay || place * carryDelay;
    return wheel;
  });
  if (frame === undefined) {
    lastFrame = performance.now();
    frame = requestAnimationFrame(advance);
  }
}

function stop() {
  if (frame !== undefined) cancelAnimationFrame(frame);
  frame = undefined;
  wheels.value = [];
}

function onMotionPreference(event: MediaQueryListEvent) {
  if (event.matches) stop();
}

function enter() {
  observer?.disconnect();
  seen = true;
  rollTo(amount.value, 0);
}

watch(amount, (next, previous) => {
  if (seen) rollTo(next, previous);
});

onMounted(() => {
  motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  motion.addEventListener('change', onMotionPreference);
  if (root.value && typeof IntersectionObserver !== 'undefined') {
    observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.intersectionRatio >= .25)) enter();
    }, {threshold: .25});
    observer.observe(root.value);
  } else {
    enter();
  }
});

onBeforeUnmount(() => {
  observer?.disconnect();
  motion?.removeEventListener('change', onMotionPreference);
  stop();
});

const rendered = computed(() => wheels.value.map(wheel => {
  const {position, target, velocity} = wheel.roll;
  const width = Math.max(0, wheel.width.position);
  const speed = Math.abs(velocity);
  const faces = Array.from({length: 4}, (_, offset) => {
    const digitIndex = Math.floor(position) - 1 + offset;
    const quotient = wheel.quotient + (digitIndex - target);
    const angle = clamp((digitIndex - position) / .9, -1.5, 1.5);
    const depth = Math.cos(angle);
    return {
      digit: quotient < 0 || (!fixedPlace(wheel.place) && quotient === 0) ? '' : String((digitIndex % 10 + 10) % 10),
      style: {transform: `translate(-50%, ${.9 * Math.sin(angle)}em) scaleY(${depth})`, opacity: depth ** 3},
    };
  });
  const blur = Math.round(Math.min(speed * .0032, .16) * fontSize * 4) / 4;
  const filterId = `${id}-wheel-${wheel.place}`;
  return {
    place: wheel.place, faces, filterId, blur, width,
    opacity: clamp(width * 1.5 - .2, 0, 1),
    scale: `scale(${.45 + .55 * Math.min(width, 1)}, ${1 + Math.min(speed * fontSize * .00005, .16)})`,
  };
}));
</script>

<template>
  <span ref="root" class="klm-odometer">
    <span v-if="!rendered.length" class="klm-odometer-value">{{label}}</span>
    <template v-else>
      <span class="klm-odometer-accessible">{{label}}</span>
      <span class="klm-odometer-reels" aria-hidden="true">
        <template v-for="wheel in rendered" :key="wheel.place">
          <span class="klm-odometer-wheel"
            :style="{inlineSize: wheel.width+'ch', opacity: wheel.opacity, transform: wheel.scale,
              filter: wheel.blur ? 'url(#'+wheel.filterId+')' : undefined}">
            <span v-for="(face, index) in wheel.faces" :key="index" class="klm-odometer-digit" :style="face.style">{{face.digit}}</span>
          </span>
          <span v-if="separator && wheel.place && wheel.place % 3 === 0" class="klm-odometer-group"
            :style="{inlineSize: wheel.width * .36+'em', opacity: wheel.opacity}">{{separator}}</span>
        </template>
      </span>
      <svg width="0" height="0" class="klm-odometer-filters" aria-hidden="true">
        <defs>
          <filter v-for="wheel in rendered" :id="wheel.filterId" :key="wheel.place"
            x="-20%" y="-60%" width="140%" height="220%">
            <feGaussianBlur :stdDeviation="'0 '+wheel.blur"/>
          </filter>
        </defs>
      </svg>
    </template>
  </span>
</template>

<style scoped>
.klm-odometer {
  position: relative;
  display: inline-flex;
  align-items: center;
  min-block-size: 1.32em;
  font-variant-numeric: tabular-nums;
  line-height: 1;
  letter-spacing: normal;
  white-space: nowrap;
}
.klm-odometer-reels {
  display: inline-flex;
  align-items: center;
  block-size: 1.32em;
  overflow: hidden;
  mask-image: linear-gradient(transparent, black 20%, black 80%, transparent);
}
.klm-odometer-wheel, .klm-odometer-group {
  position: relative;
  flex: none;
  block-size: 1em;
}
.klm-odometer-group { overflow: hidden; text-align: center; }
.klm-odometer-digit { position: absolute; inset-block-start: 0; left: 50%; }
.klm-odometer-filters, .klm-odometer-accessible { position: absolute; }
.klm-odometer-accessible {
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
