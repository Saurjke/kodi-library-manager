import {shallowRef, type ObjectDirective} from 'vue';
import {cursorTipFromKeyboardFocus, cursorTipFromMouse, titleTipPosition, type CursorTipPosition, type TitleTipPosition} from './cursorTooltip';

type Tip = TitleTipPosition & {text:string};
const bindings = new WeakMap<HTMLElement, {text:string; controller:AbortController}>();
// CSS clamps horizontally using the rendered width of the popover.
const cursorWidth = 0;
let anchor:HTMLElement|null = null;
export const controlTooltip = shallowRef<Tip|null>(null);

export function hideControlTooltip() {
  anchor=null;
  controlTooltip.value=null;
}
export function dismissControlTooltipOnEscape(event:KeyboardEvent) {
  if(event.key==='Escape')hideControlTooltip();
}
export function dismissControlTooltip(event:PointerEvent) {
  if(anchor&&event.target instanceof Node&&!anchor.contains(event.target))hideControlTooltip();
}

export const vControlTooltip:ObjectDirective<HTMLElement,string> = {
  mounted(el, binding) {
    const controller = new AbortController();
    const options = {signal:controller.signal};
    const data = {text:binding.value, controller};
    bindings.set(el,data);

    function show(position:CursorTipPosition|null) {
      if (!data.text || !position) return;
      anchor=el;
      controlTooltip.value={...titleTipPosition(position),text:data.text};
    }
    function hide() {
      if (anchor===el) hideControlTooltip();
    }
    function follow(event:PointerEvent) {
      if (event.pointerType!=='touch') show(cursorTipFromMouse(event,cursorWidth));
    }
    el.addEventListener('pointerenter',follow,options);
    el.addEventListener('pointermove',follow,options);
    el.addEventListener('pointerleave',hide,options);
    el.addEventListener('focus',event=>show(cursorTipFromKeyboardFocus(event,cursorWidth)),options);
    el.addEventListener('blur',hide,options);
    el.addEventListener('pointerup',event=>{
      if(event.pointerType==='touch'&&el.hasAttribute('data-tooltip-touch'))show(cursorTipFromMouse(event,cursorWidth));
    },options);
  },
  updated(el,binding) {
    const data=bindings.get(el);
    if(!data||binding.value===data.text)return;
    data.text=binding.value;
    if(anchor!==el)return;
    if(!data.text)hideControlTooltip();
    else if(controlTooltip.value)controlTooltip.value={...controlTooltip.value,text:data.text};
  },
  beforeUnmount(el) {
    bindings.get(el)?.controller.abort();
    bindings.delete(el);
    if(anchor===el)hideControlTooltip();
  },
};
