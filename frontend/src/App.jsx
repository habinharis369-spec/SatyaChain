
import './App.css'

function App() {
  return (
    <div className="satyachain">

      {/* Navigation */}
      <nav className="navbar">
        <a href="#home" className="brand">
          <span className="brand-symbol">🔗</span>
          <span>Satya<span className="brand-highlight">Chain</span></span>
        </a>

        <div className="nav-links">
          <a href="#home">Home</a>
          <a href="#features">Features</a>
          <a href="#how-it-works">How It Works</a>
          <a href="#about">About</a>
        </div>

        <div className="nav-buttons">
          <a href="/accounts/login/" className="login-btn">
            Login
          </a>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="hero-section" id="home">

        <div className="hero-content">
          <div className="hero-tag">
            <span>♢</span>
            Tamper-Proof · Verifiable · Trusted
          </div>

          <h1>
            Trusted Digital
            <span className="hero-highlight"> Certificates</span>
          </h1>

          <p className="hero-description">
            SatyaChain is a digital credential generation and verification
            platform that automates certificate issuance and ensures
            authenticity with instant QR verification.
          </p>

          <div className="hero-buttons">
            <a href="/accounts/register/" className="primary-btn">
              + Generate Certificate →
            </a>

            <a href="#verify" className="secondary-btn">
              ▦ Verify Certificate
            </a>
          </div>
        </div>

        {/* Certificate Preview */}
        <div className="hero-visual">
          <div className="certificate-card">

            <div className="certificate-trophy">🏆</div>

            <h2>Certificate of Achievement</h2>

            <p className="certificate-small">
              DIGITAL CREDENTIAL · SATYACHAIN
            </p>

            <div className="certificate-line"></div>

            <p className="certificate-subtitle">
              This certificate is proudly presented to
            </p>

            <h3 className="certificate-name">Alex Johnson</h3>

            <p className="certificate-text">
              For successfully completing the program and
              demonstrating outstanding achievement.
            </p>

            <div className="certificate-footer">
              <div>
                <strong>Authorized Signature</strong>
                <p>SatyaChain</p>
              </div>

              <div className="qr-placeholder">
                ▦
              </div>
            </div>
          </div>

          <div className="floating-check">
            ✓
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="features-section" id="features">

        <div className="section-heading">
          <span className="section-tag">OUR ADVANTAGES</span>

          <h2>
            Why <span className="brand-highlight">SatyaChain?</span>
          </h2>

          <p>
            A secure, simple, and efficient platform for digital
            certificate management.
          </p>
        </div>

        <div className="features-grid">

          <div className="feature-card blue-card">
            <div className="feature-icon">🛡️</div>
            <h3>Tamper-Proof</h3>
            <p>
              Certificates are digitally secured and designed
              to protect against unauthorized modifications.
            </p>
          </div>

          <div className="feature-card purple-card">
            <div className="feature-icon">⚡</div>
            <h3>Instant Verification</h3>
            <p>
              Verify certificate authenticity quickly using
              a unique QR code.
            </p>
          </div>

          <div className="feature-card green-card">
            <div className="feature-icon">⚙️</div>
            <h3>Automated Generation</h3>
            <p>
              Create and distribute digital certificates
              efficiently with automated generation.
            </p>
          </div>

          <div className="feature-card orange-card">
            <div className="feature-icon">👥</div>
            <h3>Structured Governance</h3>
            <p>
              Role-based access for Super Admin, Event
              Organizers, and Public Verifiers.
            </p>
          </div>

        </div>

        {/* How It Works */}
        <div className="how-it-works" id="how-it-works">

          <h2>⚙️ How It Works</h2>

          <div className="steps-grid">

            <div className="step">
              <div className="step-number">1</div>
              <div>
                <h3>Add Details</h3>
                <p>
                  Enter certificate and recipient information.
                </p>
              </div>
            </div>

            <div className="step">
              <div className="step-number">2</div>
              <div>
                <h3>Generate</h3>
                <p>
                  Create a digital certificate.
                </p>
              </div>
            </div>

            <div className="step">
              <div className="step-number">3</div>
              <div>
                <h3>Verify</h3>
                <p>
                  Scan the QR code and confirm authenticity.
                </p>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* Verification Section */}
      <section className="verify-section" id="verify">
        <div className="verify-content">
          <h2>Verify Your Certificate</h2>

          <p>
            Check the authenticity of your digital credential
            through the SatyaChain verification platform.
          </p>

          <a href="/accounts/login/" className="verify-btn">
            Verify Certificate →
          </a>
        </div>
      </section>

      {/* Footer */}
      <footer className="footer" id="about">

        <div className="footer-brand">
          Satya<span className="brand-highlight">Chain</span>
        </div>

        <p>Digital Credentials. Trusted Verification.</p>

        <p>
          A digital certificate generation and verification platform.
        </p>

        <div className="footer-bottom">
          © 2026 SatyaChain. All rights reserved.
        </div>
      </footer>

    </div>
  )
}

export default App
