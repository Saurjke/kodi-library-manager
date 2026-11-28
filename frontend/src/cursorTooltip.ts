/** Common cursor-anchored (not element-anchored) positioning for passive tooltips.
 * CSS .klm-cursor-tooltip centers the tooltip above these coordinates.
 * Keyboard focus is handled separately so mouse clicks never cause a jump.
 */
export type CursorTipPosition = {x:number,y:number};
export type TitleTipPosition = CursorTipPosition & {below:boolean};
export function cursorTipAt(x:number,y:number,width=320):CursorTipPosition{
 const half=Math.min(width, Math.max(0,window.innerWidth-24))/2;
 return {
  x:Math.min(window.innerWidth-half-12,Math.max(half+12,x)),
  y:Math.max(32,y-14)
 };
}
export function cursorTipFromMouse(e:MouseEvent,width=320):CursorTipPosition{
 return cursorTipAt(e.clientX,e.clientY,width);
}
export function cursorTipFromKeyboardFocus(e:FocusEvent,width=320):CursorTipPosition|null{
 const el=e.currentTarget as HTMLElement|null;
 if(!el||!el.matches(':focus-visible'))return null;
 const r=el.getBoundingClientRect();
 return cursorTipAt(r.left+r.width/2,r.top,width);
}

export function titleTipPosition(position:CursorTipPosition):TitleTipPosition{
 const below=position.y<100;
 return {...position,y:below?position.y+28:position.y,below};
}
