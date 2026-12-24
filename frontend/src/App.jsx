import { useState } from 'react'
import './App.css'

const configElement = document.getElementById('satyachain-config')
let siteConfig = {}

try {
  siteConfig = configElement ? JSON.parse(configElement.textContent) : {}
} catch {
  siteConfig = {}
}

const isAuthenticated = Boolean(siteConfig.isAuthenticated)
const username = siteConfig.username || ''
const csrfToken = siteConfig.csrfToken || ''

function SatyaChainLogo({ compact = false }) {
  return (
    <span className={`sc-logo ${compact ? 'sc-logo-compact' : ''}`}>
      <svg
        className="sc-logo-mark"
        viewBox="0 0 40 32"
        role="img"
        aria-label="SatyaChain metallic chain-link logo"
      >
        <defs>
          <linearGradient id="scMetal" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#e8e8ef" />
            <stop offset="48%" stopColor="#9999ad" />
            <stop offset="100%" stopColor="#d6d5df" />
          </linearGradient>
        </defs>
        <g
          fill="none"
          stroke="url(#scMetal)"
          strokeWidth="3.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M16.1 8.1 12.7 4.7a7 7 0 0 0-9.9 9.9l7.1 7.1a7 7 0 0 0 9.9 0l3.1-3.1" />
          <path d="m23.9 23.9 3.4 3.4a7 7 0 0 0 9.9-9.9l-7.1-7.1a7 7 0 0 0-9.9 0l-3.1 3.1" />
          <path d="m13.9 18.1 12.2-12.2" opacity=".82" />
          <path d="m26.1 13.9-12.2 12.2" opacity=".82" />
        </g>
      </svg>
      {!compact && (
        <span className="sc-logo-word">
          Satya<span>Chain</span>
        </span>
      )}
    </span>
  )
}

const projectModules = [
  {
    number: '01',
    category: 'GOVERNANCE',
    title: 'Super Admin & Institutional Governance',
    description: 'Manage platform oversight, organizer approvals, user access, and accountability through audit records.',
    icon: '◇',
  },
  {
    number: '02',
    category: 'EVENT MANAGEMENT',
    title: 'Organizer & Event Setup',
    description: 'Create and manage events, configure certificate designs, and prepare issuance workflows.',
    icon: '▤',
  },
  {
    number: '03',
    category: 'DATA VALIDATION',
    title: 'Bulk Participant Importer & Validator',
    description: 'Upload participant spreadsheets, preview records, and identify missing, invalid, or duplicate entries.',
    icon: '⇧',
  },
  {
    number: '04',
    category: 'CERTIFICATE ENGINE',
    title: 'Automated SHA-256 & QR Certificate Engine',
    description: 'Generate individual or bulk digital certificates with unique identifiers, integrity hashes, and QR codes.',
    icon: '✧',
  },
  {
    number: '05',
    category: 'PUBLIC VERIFICATION',
    title: 'Public Instant QR & PDF Verification Portal',
    description: 'Allow anyone to check certificate authenticity and status without signing in.',
    icon: '▦',
  },
  {
    number: '06',
    category: 'ANALYTICS',
    title: 'Institution-Wide & Event Analytics Dashboard',
    description: 'Review certificate activity, event-level information, and verification trends in one place.',
    icon: '▥',
  },
]

function App() {
  const [certificateId, setCertificateId] = useState('')

  function handleVerification(event) {
    event.preventDefault()
    const cleanedId = certificateId.trim()
    const uuidPattern =
      /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

    if (!uuidPattern.test(cleanedId)) {
      window.alert('Please enter a valid certificate ID (UUID).')
      return
    }

    window.location.assign(
      `/accounts/verify-certificate/${encodeURIComponent(cleanedId)}/`,
    )
  }

  return (
    <div className="satyachain">
      <nav className="navbar" aria-label="Main navigation">
        <a href="#home" className="brand" aria-label="SatyaChain home">
          <SatyaChainLogo />
        </a>

        <div className="nav-links">
          <a href="#home">Home</a>
          <a href="#features">Features</a>
          <a href="#modules">Modules</a>
          <a href="#how-it-works">How It Works</a>
          <a href="#about">About</a>
        </div>

        <div className="nav-buttons">
          {isAuthenticated ? (
            <>
              <span className="nav-user">Hello, {username}</span>
              <a href="/accounts/dashboard/" className="nav-dashboard">Dashboard</a>
              <form method="post" action="/accounts/logout/">
                <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken} />
                <button type="submit" className="nav-logout">Logout</button>
              </form>
            </>
          ) : (
            <>
              <a href="/accounts/login/" className="login-btn">Login</a>
              <a href="/accounts/register/" className="register-btn">Register <span aria-hidden="true">↗</span></a>
            </>
          )}
        </div>
      </nav>

      <main>
        <section className="hero-section" id="home">
          <div className="hero-content">
            <div className="hero-tag">
              <span aria-hidden="true">✦</span>
              A smarter way to issue and verify credentials
            </div>

            <h1>
              Credentials you can
              <span className="hero-highlight"> trust.</span>
              <span className="hero-title-line">Verification made simple.</span>
            </h1>

            <p className="hero-description">
              Create professional digital certificates, protect their integrity,
              and verify authenticity instantly with QR-powered verification.
              One connected platform for organizers and certificate holders.
            </p>

            <div className="hero-buttons">
              <a href={isAuthenticated ? '/accounts/dashboard/' : '/accounts/register/'} className="primary-btn">
                {isAuthenticated ? 'Open Dashboard' : 'Create Your Account'} <span aria-hidden="true">→</span>
              </a>
              <a href="#verify" className="secondary-btn">
                <span aria-hidden="true">▦</span> Verify a Certificate
              </a>
            </div>

            <div className="hero-assurance">
              <span><i aria-hidden="true">✓</i> QR-based verification</span>
              <span><i aria-hidden="true">✓</i> Secure digital records</span>
            </div>
          </div>

          <div className="hero-visual">
            <div className="hero-orbit orbit-one" />
            <div className="hero-orbit orbit-two" />
            <div className="certificate-card">
              <div className="certificate-topline">
                <SatyaChainLogo compact />
                <span className="certificate-small">DIGITAL CREDENTIAL</span>
                <span className="certificate-seal" aria-label="Verified seal">✓</span>
              </div>
              <div className="certificate-trophy" aria-hidden="true">✦</div>
              <p className="certificate-kicker">CERTIFICATE OF</p>
              <h2>Achievement</h2>
              <p className="certificate-subtitle">This certificate is proudly presented to</p>
              <h3 className="certificate-name">Alex Johnson</h3>
              <div className="certificate-line" />
              <p className="certificate-text">
                For successfully completing the program and demonstrating
                outstanding achievement.
              </p>
              <div className="certificate-footer">
                <div className="certificate-signature">
                  <strong>SatyaChain</strong>
                  <span>Authorized Platform</span>
                </div>
                <div className="qr-placeholder" aria-label="QR code preview">
                  <span>▦</span>
                  <small>SCAN TO VERIFY</small>
                </div>
              </div>
            </div>
            <div className="floating-check"><span>✓</span><div><strong>Verified</strong><small>Credential secure</small></div></div>
            <div className="floating-chip"><span aria-hidden="true">⌁</span> Instant QR check</div>
          </div>
        </section>

        <section className="trust-strip" aria-label="Platform highlights">
          <div className="trust-item"><span className="trust-icon">◈</span><div><strong>Integrity-focused</strong><small>Protected credential records</small></div></div>
          <div className="trust-divider" />
          <div className="trust-item"><span className="trust-icon">▦</span><div><strong>QR-powered</strong><small>Simple public verification</small></div></div>
          <div className="trust-divider" />
          <div className="trust-item"><span className="trust-icon">♧</span><div><strong>Role-based access</strong><small>Clear platform governance</small></div></div>
        </section>

        <section className="features-section" id="features">
          <div className="section-heading">
            <span className="section-tag">THE SATYACHAIN ADVANTAGE</span>
            <h2>Trust every credential.<br /><span className="brand-highlight">Verify every achievement.</span></h2>
            <p>Everything needed to create, manage, and authenticate digital certificates in one place.</p>
          </div>

          <div className="features-grid">
            <article className="feature-card blue-card">
              <div className="feature-icon" aria-hidden="true">◇</div>
              <span className="feature-number">01 / SECURITY</span>
              <h3>Tamper-Proof Records</h3>
              <p>Digital integrity checks help identify unauthorized changes and protect certificate authenticity.</p>
              <span className="feature-arrow" aria-hidden="true">↗</span>
            </article>
            <article className="feature-card purple-card">
              <div className="feature-icon" aria-hidden="true">▦</div>
              <span className="feature-number">02 / VERIFICATION</span>
              <h3>Instant QR Verification</h3>
              <p>Scan a unique QR code or enter a certificate ID to check its verification status.</p>
              <span className="feature-arrow" aria-hidden="true">↗</span>
            </article>
            <article className="feature-card green-card">
              <div className="feature-icon" aria-hidden="true">✧</div>
              <span className="feature-number">03 / GENERATION</span>
              <h3>Automated Generation</h3>
              <p>Generate individual and bulk certificates with consistent designs and unique credentials.</p>
              <span className="feature-arrow" aria-hidden="true">↗</span>
            </article>
            <article className="feature-card orange-card">
              <div className="feature-icon" aria-hidden="true">♧</div>
              <span className="feature-number">04 / GOVERNANCE</span>
              <h3>Structured Governance</h3>
              <p>Organized access for Super Admins, Event Organizers, and Public Verifiers.</p>
              <span className="feature-arrow" aria-hidden="true">↗</span>
            </article>
          </div>
        </section>

        <section className="modules-section" id="modules">
          <div className="section-heading">
            <span className="section-tag">THE PLATFORM ARCHITECTURE</span>
            <h2>Six connected modules.<br /><span className="brand-highlight">One trusted credential platform.</span></h2>
            <p>SatyaChain brings governance, event operations, certificate generation, verification, and analytics together.</p>
          </div>
          <div className="modules-grid">
            {projectModules.map((module) => (
              <article className="module-card" key={module.number}>
                <div className="module-card-top">
                  <span className="module-icon" aria-hidden="true">{module.icon}</span>
                  <span className="module-number">{module.number}</span>
                </div>
                <span className="module-category">{module.category}</span>
                <h3>{module.title}</h3>
                <p>{module.description}</p>
                <div className="module-card-footer"><span>Platform module</span><span aria-hidden="true">↗</span></div>
              </article>
            ))}
          </div>
        </section>

        <section className="roles-section" id="about">
          <div className="roles-intro">
            <span className="section-tag">ONE PLATFORM, CLEAR ROLES</span>
            <h2>Designed for every step of the <span className="brand-highlight">credential journey.</span></h2>
            <p>SatyaChain brings the people who issue, manage, and verify credentials into one organized platform.</p>
          </div>
          <div className="roles-list">
            <div className="role-card"><span className="role-icon">⌘</span><div><h3>Super Admin</h3><p>Oversees platform activity and organizer approvals.</p></div><span className="role-index">01</span></div>
            <div className="role-card"><span className="role-icon">▤</span><div><h3>Event Organizer</h3><p>Manages events, designs, and certificate issuance.</p></div><span className="role-index">02</span></div>
            <div className="role-card"><span className="role-icon">✓</span><div><h3>Public Verifier</h3><p>Checks certificate authenticity without signing in.</p></div><span className="role-index">03</span></div>
          </div>
        </section>

        <section className="how-it-works" id="how-it-works">
          <div className="how-heading">
            <span className="section-tag">A SIMPLE THREE-STEP FLOW</span>
            <h2>From creation to <span>confidence.</span></h2>
            <p>A clear process for issuing and checking digital credentials.</p>
          </div>
          <div className="steps-grid">
            <div className="step"><div className="step-top"><span className="step-number">01</span><span className="step-symbol">✎</span></div><h3>Add Details</h3><p>Organizers enter event and participant information.</p></div>
            <div className="step"><div className="step-top"><span className="step-number">02</span><span className="step-symbol">✧</span></div><h3>Generate</h3><p>SatyaChain creates a unique digital certificate.</p></div>
            <div className="step"><div className="step-top"><span className="step-number">03</span><span className="step-symbol">▦</span></div><h3>Verify</h3><p>Anyone can scan the QR code or check the certificate ID.</p></div>
          </div>
        </section>

        <section className="verify-section" id="verify">
          <div className="verify-content">
            <div className="verify-emblem">▦</div>
            <span className="section-tag">OPEN VERIFICATION</span>
            <h2>Have a certificate?<br /><span>Check its authenticity.</span></h2>
            <p>Enter the certificate ID printed on your certificate to view its verification result. No account is required.</p>
            <form className="verify-form" onSubmit={handleVerification}>
              <input
                className="verify-input"
                type="text"
                value={certificateId}
                onChange={(event) => setCertificateId(event.target.value)}
                placeholder="Enter certificate ID (UUID)"
                aria-label="Certificate ID"
                autoComplete="off"
                required
              />
              <button type="submit" className="verify-btn">Verify Now <span aria-hidden="true">→</span></button>
            </form>
            <p className="verify-hint"><span aria-hidden="true">🔒</span> Public verification · No login needed</p>
          </div>
        </section>
      </main>

      <footer className="footer">
        <div className="footer-main">
          <div className="footer-about">
            <a href="#home" className="footer-brand-link" aria-label="SatyaChain home"><SatyaChainLogo /></a>
            <p>Digital credentials built around trust, transparency, and easy verification.</p>
          </div>
          <div className="footer-nav"><strong>Explore</strong><a href="#features">Features</a><a href="#modules">Six Modules</a><a href="#how-it-works">How It Works</a><a href="#about">About SatyaChain</a></div>
          <div className="footer-nav"><strong>Get started</strong><a href="/accounts/login/">Login</a><a href="/accounts/register/">Create an account</a><a href="#verify">Verify a certificate</a></div>
        </div>
        <div className="footer-bottom">© 2026 SatyaChain. All rights reserved. <span>Digital Credentials. Trusted Verification.</span></div>
      </footer>
    </div>
  )
}

export default App
