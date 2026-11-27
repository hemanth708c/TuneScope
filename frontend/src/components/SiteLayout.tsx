import type { ReactNode } from 'react'
import { NavLink } from 'react-router'
import type { NavigationItem } from '../types/navigation'

const navigation: NavigationItem[] = [
  { label: 'Home', to: '/', end: true },
  { label: 'Analyze', to: '/predict' },
  { label: 'History', to: '/history' },
  { label: 'About', to: '/about' },
]

function SoundMark() {
  return (
    <span className="sound-mark" aria-hidden="true">
      <span />
      <span />
      <span />
      <span />
      <span />
    </span>
  )
}

function SiteLayout({ children }: { children: ReactNode }) {
  return (
    <div className="site-shell">
      <header className="site-header">
        <NavLink className="brand" to="/" aria-label="TuneScope home">
          <span className="brand-icon"><SoundMark /></span>
          <span className="brand-name">Tune<span>Scope</span></span>
        </NavLink>

        <nav className="main-nav" aria-label="Main navigation">
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link${isActive ? ' is-active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="header-note">
          <span className="header-note-dot" />
          <span>GTZAN genre study</span>
        </div>
      </header>

      <main>{children}</main>

      <footer className="site-footer">
        <span>TuneScope <span className="footer-divider">/</span> Music genre classification</span>
        <span>Four models. One audio analysis.</span>
      </footer>
    </div>
  )
}

export default SiteLayout
