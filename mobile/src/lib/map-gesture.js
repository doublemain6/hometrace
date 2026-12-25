export const HOLD_MS = 350
export const ENTER_MS = 650
export const inside = (p, r) => p.x >= r.left && p.x <= r.right && p.y >= r.top && p.y <= r.bottom
export const edgeScroll = (y, r) => y < r.top || y > r.bottom ? 0 : y < r.top + 48 ? -12 : y > r.bottom - 48 ? 12 : 0
export function excludedSpaces(spaces, id) {
  const ids = new Set([id])
  while (true) {
    const extra = spaces.filter(s => ids.has(s.parent_id) && !ids.has(s.id))
    if (!extra.length) return ids
    extra.forEach(s => ids.add(s.id))
  }
}
export function createMapGesture(o) {
  const s = o.state
  let pending, hold, hover, tick, targets = [], viewport, measuring = false, targetKey = '', navigating = false, transition, tap, token = 0
  const clearHover = () => { clearTimeout(hover); targetKey = ''; s.hover = '' }
  async function measure() {
    if (measuring) return
    measuring = true
    try { const data = await o.measure(); targets = data.targets; viewport = data.viewport } finally { measuring = false }
  }
  const at = p => targets.find(t => inside(p, t.rect))
  async function start(point) {
    if (s.active || o.busy()) return
    clearTimeout(hold)
    const request = ++token
    pending = { point, latest: point, moved: false, at: Date.now() }
    await measure()
    if (!pending || request !== token) return
    pending.target = at(point)
    if (!pending.target || pending.target.kind === 'parent') return
    hold = setTimeout(() => {
      if (!pending || pending.moved) return
      s.subject = o.begin(pending.target)
      if (!s.subject) return
      s.active = true; s.x = pending.latest.x; s.y = pending.latest.y; tap = null
      tick = setInterval(async () => {
        if (!s.active || navigating) return
        const delta = viewport ? edgeScroll(s.y, viewport) : 0
        if (delta) o.scroll(delta)
        await measure(); updateHover()
      }, 40)
    }, Math.max(0, HOLD_MS - (Date.now() - pending.at)))
  }
  function move(point) {
    if (pending) {
      pending.latest = point
      if (Math.hypot(point.x-pending.point.x,point.y-pending.point.y)>9) {pending.moved=true;clearTimeout(hold)}
    }
    if(s.active){s.x=point.x;s.y=point.y;updateHover()}
  }
  function updateHover() {
    if(navigating || (transition && Math.hypot(s.x-transition.x,s.y-transition.y)<18)) return
    const target=at(s)
    if(!target || target.kind==='item' || !o.canEnter(target,s.subject)){clearHover();return}
    const key=target.kind+':'+target.id
    if(targetKey===key)return
    clearHover();targetKey=key;s.hover=key
    hover=setTimeout(async()=>{
      if(!s.active||targetKey!==key)return
      navigating=true
      try{await o.navigate(target.id);transition={x:s.x,y:s.y};await measure()}catch(e){o.error(e)}finally{navigating=false;clearHover()}
    },ENTER_MS)
  }
  async function end(cancelled=false){
    const active=s.active, press=pending
    if(press&&!press.target){await measure();press.target=at(press.point)}
    clearTimeout(hold);clearInterval(tick);clearHover();pending=null;token++
    if(active){
      if(navigating){s.active=false;return o.cancel()}
      const subject=s.subject,target=at(s),point={x:s.x,y:s.y}
      s.active=false;s.subject=null;transition=null
      return cancelled?o.cancel():o.drop(subject,target,point)
    }
    if(!cancelled&&press&&!press.moved&&press.target){
      const key=press.target.kind+':'+press.target.id,now=Date.now(),twice=tap?.key===key&&now-tap.at<330
      tap=twice?null:{key,at:now};o.tap(press.target,twice)
    }
  }
  function dispose(){clearTimeout(hold);clearTimeout(hover);clearInterval(tick);pending=null;token++;s.active=false;s.subject=null}
  return{start,move,end,dispose}
}
