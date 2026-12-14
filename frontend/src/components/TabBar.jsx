import { VOICE_COPY } from '../constants'
import Icon from './Icon'

const TABS = [
  { key: 'home', path: '/', icon: 'home' },
  { key: 'missions', path: '/missions', icon: 'route' },
  { key: 'wrong', path: '/wrong', icon: 'note' },
  { key: 'settings', path: '/settings', icon: 'sliders' },
]

export default function TabBar({ current, go }) {
  return (
    <nav className="tabbar">
      {TABS.map((t) => {
        const on = t.key === current
        const icon = on && t.key === 'home' ? 'homeFilled' : t.icon
        return (
          <button key={t.key} className={on ? 'tab on' : 'tab'} onClick={() => go(t.path)}>
            <Icon name={icon} />
            <span>{VOICE_COPY.tabs[t.key]}</span>
          </button>
        )
      })}
    </nav>
  )
}
