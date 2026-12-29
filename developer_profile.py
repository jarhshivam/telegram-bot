from html import escape as _html_escape
import io
from xml.sax.saxutils import escape as _xml_escape
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer


PUBLIC_SKILLS: dict[str, list[str]] = {
    "Cybersecurity & Security Operations": [
        "Windows Event Viewer & Windows Security Event Logs (Event ID 4625 log analysis)",
        "SIEM Fundamentals & Splunk (log search fundamentals)",
        "Wireshark (packet inspection)",
        "OSINT Basics (Sherlock, ExifTool, OSINT Framework)",
        "FFprobe / ExifTool Media Forensics",
        "Linux & Kali Linux Fundamentals, Authentication & Security Monitoring",
    ],
    "Programming Languages & Databases": [
        "Python, C++, Java (OOP Fundamentals)",
        "MySQL, SQL Fundamentals & CRUD Operations",
        "MongoDB (Mongoose / NoSQL Schema Design)",
        "SQLite & SQLAlchemy",
    ],
    "Web & Backend Development": [
        "HTML5, CSS3, JavaScript (ES6+, async/await, Fetch API)",
        "React.js, Next.js, Vite, Tailwind CSS",
        "Node.js, Express.js & FastAPI",
        "REST APIs, Webhooks, JSON & Data Validation / Error Handling",
    ],
    "Development, Cloud & Platform Tools": [
        "VS Code, Git & GitHub, Android Studio, NetBeans, Termux",
        "Railway, Netlify, Vercel & GitHub Pages Deployment",
        "Telegram Bot Automation & AI Application Development",
    ],
}


def get_public_skills_profile() -> dict:
  """Returns only public non-personal technical skills (no address, contact, or resume info)."""
  return {
      "name": "SHIVAM YADAV",
      "brand": "SHIVAM DEVELOPER",
      "headline": "Technical & Cybersecurity Skills",
      "locked": True,
      "skills": PUBLIC_SKILLS,
  }


def get_unlocked_developer_profile() -> dict:
  """Returns complete developer details, internship, projects, and contact info after password unlock."""
  return {
      "name": "SHIVAM YADAV",
      "brand": "SHIVAM DEVELOPER",
      "handle": "@developershivvam",
      "headline": (
          "B.Sc. Computer Science Student | Aspiring Software Engineer | "
          "Cybersecurity Enthusiast | SOC Analyst Aspirant"
      ),
      "location": "Mumbai, Maharashtra, India",
      "email": "jarhshivam@gmail.com",
      "phone": "+91 8960395474",
      "github": "https://github.com/jarhshivam",
      "linkedin": "https://www.linkedin.com/in/shivam-yadav-790739321/",
      "telegram": "https://t.me/developershivvam",
      "bot": "https://t.me/Reeldownlaoderbyshivam27_bot",
      "summary": (
          "Motivated and technology-driven Computer Science student pursuing a Bachelor of Science "
          "in Computer Science from Bhavan's College (Empowered Autonomous), Mumbai. Interested in "
          "Cybersecurity, Security Operations (SOC Analyst L1), Software Development, and Artificial "
          "Intelligence. Backed by foundational knowledge in Python, C++, Java, SQL, NoSQL (MongoDB), "
          "full-stack web development, Linux, OSINT, Splunk, Wireshark, and a 30-hour MasterSoft ERP "
          "Solutions internship in Data Validation and Error Handling."
      ),
      "objective": (
          "To begin a professional career in the IT industry as a SOC Analyst (L1), Cybersecurity Analyst, "
          "or Junior Software Developer—applying Computer Science fundamentals to build secure, reliable "
          "software and strengthen security operations."
      ),
      "education": [
          {
              "degree": "Bachelor of Science – Computer Science (B.Sc. CS)",
              "institution": "Bhavan's College (Empowered Autonomous), Andheri West, Mumbai, Maharashtra",
              "stage": "Third Year (T.Y.B.Sc. Computer Science), Semester V",
              "expected_graduation": "2027",
              "cgpa": "7.25 (First-Year CGPA)",
          }
      ],
      "internship": {
          "company": "MasterSoft ERP Solutions",
          "role": "Community Engagement Program Intern",
          "project": "Data Validation and Error Handling",
          "duration": "30 Hours",
          "highlights": [
              "Worked on data validation rules and identifying/handling invalid data in ERP workflows.",
              "Studied error handling, exception management, data accuracy, consistency, and software reliability.",
          ],
      },
      "skills": PUBLIC_SKILLS,
      "projects": [
          {
              "title": "ReelTube — Reel Downloader, PDF Studio & Deploy Hub Ecosystem",
              "stack": "React, Vite, Tailwind CSS, FastAPI, python-telegram-bot, FFmpeg, SQLite",
              "url": "https://t.me/Reeldownlaoderbyshivam27_bot",
              "desc": (
                  "3D Web SaaS + Telegram Bot (@Reeldownlaoderbyshivam27_bot) featuring HD Reels/Shorts "
                  "downloads, FFprobe/ExifTool metadata forensics, 17-tool PDF & Word Studio, and ZIP "
                  "Website/Bot Deploy Hub."
              ),
          },
          {
              "title": "Book Management System (NoSQL)",
              "stack": "Node.js, Express.js, MongoDB, Mongoose, HTML/CSS/JavaScript",
              "url": "https://github.com/jarhshivam/book-management-nosql",
              "desc": (
                  "RESTful CRUD web application backed exclusively by MongoDB with Mongoose schema "
                  "validation, search, status filtering, and one-click Available/Borrowed toggling."
              ),
          },
          {
              "title": "Abhi Photo Studio — Full-Stack Web Solution",
              "stack": "React, TypeScript, Vite, Tailwind CSS, Node.js, Express.js, MongoDB",
              "url": "https://github.com/jarhshivam/ABHI-PHOTO-STUDIO",
              "desc": (
                  "Full-stack studio web application combining a React + Tailwind frontend with an "
                  "Express + Mongoose backend and Vercel/Netlify deployment configurations."
              ),
          },
          {
              "title": "Songaon Community Website & Python Automation Bots",
              "stack": "HTML5, CSS3, JavaScript, GitHub Pages, Python",
              "url": "https://github.com/jarhshivam/sonagaon.github.io",
              "desc": (
                  "Multi-page responsive community website deployed via GitHub Pages workflows, plus "
                  "Python bots for Telegram command automation (telegram-bot) and lookup utilities (Numberinfo)."
              ),
          },
          {
              "title": "FraudShield Web — Cybersecurity & Fraud Awareness Platform",
              "stack": "Next.js / TypeScript / SQLite / OSINT & SOC UI",
              "url": "https://github.com/jarhshivam",
              "desc": (
                  "Detect Fraud. Stay Ahead. SOC-inspired web application supporting suspicious mobile number "
                  "lookup, carrier/line-type intelligence, fraud reporting, complaint tracking, and digital "
                  "evidence export."
              ),
          },
          {
              "title": "RetainAI Enterprise — AI Employee Attrition Analysis Platform",
              "stack": "React, Vite, Tailwind CSS, Python, FastAPI, SQLAlchemy",
              "url": "https://github.com/jarhshivam",
              "desc": (
                  "ML workforce analytics platform with attrition prediction, Explainable AI (SHAP), What-if "
                  "analysis, K-Means clustering, Isolation Forest anomaly detection, drift monitoring, and RBAC."
              ),
          },
          {
              "title": "Online Course Enrollment System",
              "stack": "Java Swing, MySQL, JDBC",
              "url": "https://github.com/jarhshivam",
              "desc": (
                  "Multi-role academic software managing Students, Admins, Teachers, and Employees with MySQL "
                  "database connectivity, enrollment workflows, and PDF receipt generation."
              ),
          },
          {
              "title": "RehabVision AI — Rehabilitation Exercise Analysis",
              "stack": "Computer Vision, AI Chatbot, Python",
              "url": "https://github.com/jarhshivam",
              "desc": (
                  "Academic research/project concept combining computer-vision movement monitoring with an "
                  "AI-powered guidance chatbot."
              ),
          },
          {
              "title": "Android Hospital Management & ESP32 River Cleaning Boat",
              "stack": "Android Studio (Java/XML), ESP32 Embedded Concepts",
              "url": "https://github.com/jarhshivam",
              "desc": (
                  "Android Hospital Management UI/navigation/database concepts and 'Intelligent Things in Motion' "
                  "ESP32-based river-cleaning boat academic exhibition project."
              ),
          },
      ],
      "labs": [
          "Windows Event Viewer & Security Event Logs: Inspecting Event ID 4625 failed logins and authentication anomalies.",
          "SIEM & Network Monitoring Fundamentals: Splunk log search workflows and Wireshark packet inspection.",
          "OSINT & Media Forensics: Applying Sherlock, ExifTool, FFprobe, and OSINT Framework for digital indicators.",
          "MasterSoft ERP Data Validation Practice: Practical exception management and workflow integrity checks.",
      ],
      "career_interests": {
          "Cybersecurity": [
              "SOC Analyst – L1",
              "Cybersecurity & Information Security Analyst",
              "Security Monitoring, Threat Detection & Incident Investigation",
              "OSINT Research & Digital Forensics",
          ],
          "Software & AI Development": [
              "Junior Software Developer",
              "Python & Full-Stack Web Developer",
              "Application & AI Application Developer",
          ],
      },
      "strengths": [
          "Practical, project-oriented learner interested in secure software engineering.",
          "Problem-solving mindset across cybersecurity operations, automation, and AI tools.",
          "Strong attention to data accuracy, validation, error handling, and clean documentation.",
      ],
  }


def _para(text: str, style: ParagraphStyle) -> Paragraph:
  return Paragraph(text, style)


def build_developer_resume_pdf(output_path: str | None = None, encrypt_password: str | None = None) -> bytes:
  """Generates an ATS-friendly Resume PDF for Shivam Yadav and optionally encrypts it with a password."""
  prof = get_unlocked_developer_profile()
  buf = io.BytesIO()
  doc = SimpleDocTemplate(
      buf,
      pagesize=letter,
      leftMargin=40,
      rightMargin=40,
      topMargin=36,
      bottomMargin=36,
      title="Shivam Yadav - Resume",
      author="SHIVAM YADAV",
      subject="SOC Analyst L1 & Software Developer Resume",
  )

  base = getSampleStyleSheet()
  st_name = ParagraphStyle(
      "ResName",
      parent=base["Title"],
      fontName="Helvetica-Bold",
      fontSize=19,
      leading=22,
      textColor=colors.HexColor("#0F172A"),
      spaceAfter=2,
  )
  st_sub = ParagraphStyle(
      "ResSub",
      parent=base["Normal"],
      fontName="Helvetica-Bold",
      fontSize=9.5,
      leading=12.5,
      textColor=colors.HexColor("#3730A3"),
      spaceAfter=4,
  )
  st_contact = ParagraphStyle(
      "ResContact",
      parent=base["Normal"],
      fontName="Helvetica",
      fontSize=8.5,
      leading=12,
      textColor=colors.HexColor("#334155"),
      spaceAfter=6,
  )
  st_sec = ParagraphStyle(
      "ResSec",
      parent=base["Heading2"],
      fontName="Helvetica-Bold",
      fontSize=10.5,
      leading=13,
      textColor=colors.HexColor("#1E1B4B"),
      spaceBefore=8,
      spaceAfter=3,
  )
  st_item_title = ParagraphStyle(
      "ResItemTitle",
      parent=base["Normal"],
      fontName="Helvetica-Bold",
      fontSize=9.2,
      leading=12,
      textColor=colors.HexColor("#0F172A"),
      spaceBefore=3,
      spaceAfter=1,
  )
  st_body = ParagraphStyle(
      "ResBody",
      parent=base["Normal"],
      fontName="Helvetica",
      fontSize=8.6,
      leading=11.6,
      textColor=colors.HexColor("#1E293B"),
      spaceAfter=2,
  )
  st_bullet = ParagraphStyle(
      "ResBullet",
      parent=st_body,
      leftIndent=12,
      firstLineIndent=-8,
      spaceAfter=1.5,
  )

  story = []

  def add_section(heading: str):
    story.append(_para(_xml_escape(heading), st_sec))
    story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#6366F1"), spaceBefore=0, spaceAfter=4))

  # Header
  story.append(_para(_xml_escape(prof["name"]), st_name))
  story.append(_para(_xml_escape(prof["headline"]), st_sub))
  story.append(_para(
      f'{_xml_escape(prof["location"])} | {_xml_escape(prof["phone"])} | '
      f'<a href="mailto:{_xml_escape(prof["email"])}" color="#2563EB">{_xml_escape(prof["email"])}</a><br/>'
      f'GitHub: <a href="{_xml_escape(prof["github"])}" color="#2563EB">github.com/jarhshivam</a> | '
      f'LinkedIn: <a href="{_xml_escape(prof["linkedin"])}" color="#2563EB">linkedin.com/in/shivam-yadav-790739321</a> | '
      f'Bot: <a href="{_xml_escape(prof["bot"])}" color="#2563EB">@Reeldownlaoderbyshivam27_bot</a>',
      st_contact,
  ))

  # Summary & Objective
  add_section("CAREER OBJECTIVE & SUMMARY")
  story.append(_para(_xml_escape(prof["summary"]), st_body))
  story.append(_para(f'<b>Objective:</b> {_xml_escape(prof["objective"])}', st_body))

  # Education
  add_section("EDUCATION")
  for edu in prof["education"]:
    story.append(_para(
        f'{_xml_escape(edu["degree"])} — Expected Graduation: {_xml_escape(edu["expected_graduation"])}',
        st_item_title,
    ))
    story.append(_para(
        f'{_xml_escape(edu["institution"])} | {_xml_escape(edu["stage"])} | {_xml_escape(edu["cgpa"])}',
        st_body,
    ))

  # Internship
  intern = prof["internship"]
  add_section("INTERNSHIP EXPERIENCE")
  story.append(_para(
      f'{_xml_escape(intern["company"])} — {_xml_escape(intern["role"])} ({_xml_escape(intern["duration"])})',
      st_item_title,
  ))
  story.append(_para(f'<b>Project:</b> {_xml_escape(intern["project"])}', st_body))
  for h in intern["highlights"]:
    story.append(_para(f'• {_xml_escape(h)}', st_bullet))

  # Technical Skills
  add_section("TECHNICAL SKILLS")
  for cat, items in prof["skills"].items():
    story.append(_para(f'<b>{_xml_escape(cat)}:</b> {_xml_escape("; ".join(items))}', st_body))

  # Projects
  add_section("GITHUB & ACADEMIC PROJECTS")
  for proj in prof["projects"]:
    url = proj.get("url") or ""
    link_part = f' — <a href="{_xml_escape(url)}" color="#2563EB">{_xml_escape(url.replace("https://", ""))}</a>' if url else ""
    story.append(_para(f'{_xml_escape(proj["title"])}{link_part}', st_item_title))
    story.append(_para(f'<i>Stack: {_xml_escape(proj["stack"])}</i>', st_body))
    story.append(_para(f'• {_xml_escape(proj["desc"])}', st_bullet))

  # Security Labs & Career Focus
  add_section("SECURITY LABS, CAREER INTERESTS & STRENGTHS")
  for lab in prof["labs"]:
    story.append(_para(f'• {_xml_escape(lab)}', st_bullet))
  interests = prof["career_interests"]
  story.append(_para(f'<b>Cybersecurity Interests:</b> {_xml_escape(", ".join(interests["Cybersecurity"]))}', st_body))
  story.append(_para(f'<b>Software Engineering Interests:</b> {_xml_escape(", ".join(interests["Software & AI Development"]))}', st_body))
  story.append(_para(f'<b>Strengths:</b> {_xml_escape(" • ".join(prof["strengths"]))}', st_body))

  doc.build(story)
  pdf_bytes = buf.getvalue()

  if encrypt_password:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter()
    for page in reader.pages:
      writer.add_page(page)
    writer.encrypt(encrypt_password)
    enc_buf = io.BytesIO()
    writer.write(enc_buf)
    pdf_bytes = enc_buf.getvalue()

  if output_path:
    with open(output_path, "wb") as f:
      f.write(pdf_bytes)

  return pdf_bytes


def render_resume_site_html() -> str:
  """Renders the standalone password-gated Resume Shivam website with public Skills & @developershivvam contact."""
  pub = get_public_skills_profile()
  skill_cards = []
  for cat, items in pub["skills"].items():
    li_html = "".join(f"<li>{_html_escape(it)}</li>" for it in items)
    skill_cards.append(
        f'<div class="card"><h3>{_html_escape(cat)}</h3><ul>{li_html}</ul></div>'
    )
  skills_grid = "\n      ".join(skill_cards)

  return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Resume Shivam — SHIVAM YADAV (@developershivvam)</title>
  <meta name="description" content="Official password-protected Resume Shivam website for SHIVAM YADAV. View public technical skills, contact @developershivvam on Telegram, or unlock full resume &amp; PDF download." />
  <meta property="og:title" content="Resume Shivam — SHIVAM YADAV (@developershivvam)" />
  <meta property="og:description" content="Technical &amp; Cybersecurity Skills | Contact @developershivvam | Password-Protected Resume &amp; PDF Download" />
  <meta name="robots" content="index, follow" />
  <link rel="canonical" href="https://reels-bot-production-7f787b35.up.railway.app/sites/resume-shivam/" />
  <style>
    :root {{ color-scheme: dark; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: radial-gradient(circle at 15% 15%, #1e1b4b 0%, #020617 55%, #090d1f 100%);
      color: #e2e8f0; min-height: 100vh; line-height: 1.55;
    }}
    .wrap {{ max-width: 1040px; margin: 0 auto; padding: 28px 18px 60px; }}
    .hero {{
      background: linear-gradient(135deg, rgba(79,70,229,.28), rgba(15,23,42,.92), rgba(16,185,129,.18));
      border: 1px solid rgba(129,140,248,.45); border-radius: 24px; padding: 28px;
      box-shadow: 0 24px 60px rgba(0,0,0,.55); margin-bottom: 22px;
      display: flex; flex-wrap: wrap; justify-content: space-between; gap: 18px; align-items: center;
    }}
    .badge {{
      display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px;
      border-radius: 999px; font-size: 12px; font-weight: 700;
      background: rgba(99,102,241,.22); border: 1px solid rgba(165,180,252,.4); color: #c7d2fe;
      margin-bottom: 10px;
    }}
    h1 {{ margin: 0 0 6px; font-size: clamp(1.6rem, 3vw, 2.2rem); font-weight: 800; color: #fff; }}
    .sub {{ margin: 0; color: #a5b4fc; font-size: 0.95rem; font-weight: 600; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 8px; text-decoration: none; cursor: pointer;
      padding: 10px 16px; border-radius: 12px; font-size: 13px; font-weight: 700; border: 1px solid transparent;
      transition: transform .15s ease, opacity .15s ease;
    }}
    .btn:hover {{ transform: translateY(-1px); }}
    .btn-tg {{ background: linear-gradient(135deg, #10b981, #0ea5e9); color: #fff; }}
    .btn-bot {{ background: rgba(15,23,42,.85); border-color: rgba(148,163,184,.35); color: #e2e8f0; }}
    .btn-lock {{ background: linear-gradient(135deg, #f59e0b, #6366f1); color: #fff; }}
    .btn-pdf {{ background: linear-gradient(135deg, #6366f1, #a855f7); color: #fff; }}
    .section {{
      background: rgba(15,23,42,.82); border: 1px solid rgba(51,65,85,.85);
      border-radius: 20px; padding: 22px; margin-bottom: 20px;
    }}
    .section h2 {{ margin: 0 0 14px; font-size: 1.1rem; color: #c4b5fd; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; }}
    .card {{
      background: rgba(2,6,23,.72); border: 1px solid rgba(51,65,85,.8);
      border-radius: 14px; padding: 15px;
    }}
    .card h3 {{ margin: 0 0 8px; font-size: 0.85rem; text-transform: uppercase; letter-spacing: .04em; color: #93c5fd; }}
    .card ul {{ margin: 0; padding-left: 18px; font-size: 0.84rem; color: #cbd5e1; }}
    .card li {{ margin-bottom: 4px; }}
    .unlock-box {{ border-color: rgba(245,158,11,.45); }}
    .form-row {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px; }}
    input[type="password"] {{
      flex: 1; min-width: 220px; padding: 11px 14px; border-radius: 12px;
      border: 1px solid #334155; background: #020617; color: #fff; font-size: 14px;
    }}
    .err {{ color: #fda4af; font-size: 13px; margin-top: 8px; font-weight: 600; }}
    .hidden {{ display: none; }}
    .meta-row {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; color: #cbd5e1; margin: 10px 0 14px; }}
    .meta-row a {{ color: #7dd3fc; text-decoration: none; }}
    .proj-item {{ background: rgba(2,6,23,.75); border: 1px solid #1e293b; border-radius: 12px; padding: 14px; margin-bottom: 10px; }}
    .proj-head {{ display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-weight: 700; color: #fff; font-size: 14px; }}
    .proj-stack {{ color: #a5b4fc; font-size: 12px; font-weight: 600; margin: 3px 0; }}
    .footer {{ text-align: center; font-size: 12px; color: #94a3b8; margin-top: 28px; }}
    .footer a {{ color: #38bdf8; text-decoration: none; font-weight: 600; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <div>
        <div class="badge">Resume Shivam • Public Skills View • Personal Details Protected</div>
        <h1>SHIVAM YADAV <span style="font-size:1rem;color:#a5b4fc;">(SHIVAM DEVELOPER)</span></h1>
        <p class="sub">Technical &amp; Cybersecurity Skills • Contact: <a href="https://t.me/developershivvam" target="_blank" rel="noreferrer" style="color:#34d399;text-decoration:none;">@developershivvam</a></p>
      </div>
      <div class="actions">
        <a class="btn btn-tg" href="https://t.me/developershivvam" target="_blank" rel="noreferrer">Contact @developershivvam</a>
        <a class="btn btn-bot" href="https://t.me/Reeldownlaoderbyshivam27_bot" target="_blank" rel="noreferrer">Telegram Bot</a>
        <a class="btn btn-bot" href="/">ReelTube Studio</a>
      </div>
    </div>

    <div class="section">
      <h2>Technical &amp; Cybersecurity Skills</h2>
      <div class="grid">
      {skills_grid}
      </div>
    </div>

    <div id="lockCard" class="section unlock-box">
      <h2 style="color:#fcd34d;">Password-Protected Resume &amp; PDF Download</h2>
      <p style="margin:0;font-size:13px;color:#94a3b8;">
        Full resume, education, internship, projects, and downloadable PDF resume are restricted. Enter password to unlock or contact <a href="https://t.me/developershivvam" target="_blank" rel="noreferrer" style="color:#34d399;">@developershivvam</a> on Telegram.
      </p>
      <form id="unlockForm" class="form-row">
        <input id="pwInput" type="password" placeholder="Enter developer password..." autocomplete="off" required />
        <button id="unlockBtn" type="submit" class="btn btn-lock">Unlock Resume &amp; PDF</button>
      </form>
      <div id="errBox" class="err hidden"></div>
    </div>

    <div id="unlockedArea" class="hidden">
      <div class="section" style="border-color: rgba(16,185,129,.5);">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">
          <h2 style="margin:0;color:#6ee7b7;">Unlocked Resume — SHIVAM YADAV</h2>
          <div class="actions">
            <button id="btnPdfLocked" type="button" class="btn btn-pdf">Download Password-Locked PDF</button>
            <button id="btnPdfAts" type="button" class="btn btn-tg">Download ATS PDF</button>
            <button id="btnLockAgain" type="button" class="btn btn-bot">Lock Resume</button>
          </div>
        </div>
        <div id="unlockedBody" style="margin-top:14px;"></div>
      </div>
    </div>

    <div class="footer">
      Resume Shivam • Contact: <a href="https://t.me/developershivvam" target="_blank" rel="noreferrer">@developershivvam</a> • Powered by <a href="/">ReelTube by Shivam</a>
    </div>
  </div>

  <script>
    (function () {{
      let sessionKey = "";
      const form = document.getElementById("unlockForm");
      const pwInput = document.getElementById("pwInput");
      const errBox = document.getElementById("errBox");
      const lockCard = document.getElementById("lockCard");
      const unlockedArea = document.getElementById("unlockedArea");
      const unlockedBody = document.getElementById("unlockedBody");

      function esc(v) {{
        const d = document.createElement("div");
        d.textContent = v == null ? "" : String(v);
        return d.innerHTML;
      }}

      function showErr(msg) {{
        errBox.textContent = msg;
        errBox.classList.remove("hidden");
      }}

      function renderProfile(p) {{
        const edu = (p.education || [])[0] || {{}};
        const intern = p.internship || {{}};
        const projects = (p.projects || []).map(function (pr) {{
          const lnk = pr.url ? '<a href="' + esc(pr.url) + '" target="_blank" rel="noreferrer" style="color:#38bdf8;font-size:12px;">Open Link</a>' : "";
          return '<div class="proj-item"><div class="proj-head"><span>' + esc(pr.title) + '</span>' + lnk + '</div><div class="proj-stack">' + esc(pr.stack) + '</div><div style="font-size:12.5px;color:#cbd5e1;">' + esc(pr.desc) + '</div></div>';
        }}).join("");

        unlockedBody.innerHTML =
          '<p style="margin:0;font-weight:600;color:#e0e7ff;">' + esc(p.headline) + '</p>' +
          '<div class="meta-row">' +
            '<span>Location: ' + esc(p.location) + '</span>' +
            '<span>Email: <a href="mailto:' + esc(p.email) + '">' + esc(p.email) + '</a></span>' +
            '<span>Phone: <a href="tel:' + esc(p.phone) + '">' + esc(p.phone) + '</a></span>' +
            '<a href="' + esc(p.github) + '" target="_blank" rel="noreferrer">GitHub</a>' +
            '<a href="' + esc(p.linkedin) + '" target="_blank" rel="noreferrer">LinkedIn</a>' +
            '<a href="' + esc(p.telegram) + '" target="_blank" rel="noreferrer">Telegram (' + esc(p.handle) + ')</a>' +
          '</div>' +
          '<p style="font-size:13px;color:#cbd5e1;">' + esc(p.summary) + '</p>' +
          '<div class="grid" style="margin:14px 0;">' +
            '<div class="card"><h3>Education</h3><div style="font-weight:700;color:#fff;">' + esc(edu.degree) + '</div><div style="color:#7dd3fc;font-size:12px;">' + esc(edu.institution) + '</div><div style="font-size:12px;margin-top:4px;">' + esc(edu.stage) + ' • Expected ' + esc(edu.expected_graduation) + ' • ' + esc(edu.cgpa) + '</div></div>' +
            '<div class="card"><h3>Internship (' + esc(intern.duration) + ')</h3><div style="font-weight:700;color:#fff;">' + esc(intern.company) + '</div><div style="color:#c4b5fd;font-size:12px;">' + esc(intern.role) + ' — ' + esc(intern.project) + '</div><ul>' + (intern.highlights || []).map(function (h) {{ return '<li>' + esc(h) + '</li>'; }}).join("") + '</ul></div>' +
          '</div>' +
          '<h3 style="color:#fcd34d;margin:14px 0 8px;">GitHub &amp; Academic Projects (' + (p.projects || []).length + ')</h3>' +
          projects;
      }}

      form.addEventListener("submit", async function (e) {{
        e.preventDefault();
        errBox.classList.add("hidden");
        const pw = pwInput.value.trim();
        if (!pw) return showErr("Please enter the password.");
        try {{
          const res = await fetch("/api/developer/unlock", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{ password: pw }})
          }});
          const data = await res.json();
          if (!res.ok || !data.unlocked) throw new Error(data.detail || "Invalid password.");
          sessionKey = pw;
          pwInput.value = "";
          renderProfile(data.profile);
          lockCard.classList.add("hidden");
          unlockedArea.classList.remove("hidden");
        }} catch (err) {{
          showErr(err.message || "Unlock failed.");
        }}
      }});

      async function downloadPdf(encryptPdf) {{
        if (!sessionKey) return;
        try {{
          const res = await fetch("/api/developer/resume-pdf", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{ password: sessionKey, encrypt_pdf: encryptPdf }})
          }});
          if (!res.ok) throw new Error("Failed to download PDF.");
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = encryptPdf ? "Shivam_Yadav_Resume_Protected.pdf" : "Shivam_Yadav_Resume_ATS.pdf";
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
        }} catch (err) {{
          alert(err.message || "Download failed.");
        }}
      }}

      document.getElementById("btnPdfLocked").addEventListener("click", function () {{ downloadPdf(true); }});
      document.getElementById("btnPdfAts").addEventListener("click", function () {{ downloadPdf(false); }});
      document.getElementById("btnLockAgain").addEventListener("click", function () {{
        sessionKey = "";
        unlockedBody.innerHTML = "";
        unlockedArea.classList.add("hidden");
        lockCard.classList.remove("hidden");
      }});

      let sid = sessionStorage.getItem("rd_sid");
      if (!sid) {{
        sid = Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 10);
        sessionStorage.setItem("rd_sid", sid);
      }}
      const visStart = Number(sessionStorage.getItem("rd_resume_start") || Date.now());
      sessionStorage.setItem("rd_resume_start", String(visStart));
      function pingVisit() {{
        const dur = Math.max(0, Math.round((Date.now() - visStart) / 1000));
        fetch("/api/telemetry/heartbeat", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ session_id: sid, page: "resume-shivam", referrer: document.referrer || "", duration_sec: dur, action: false }})
        }}).catch(function () {{}});
      }}
      pingVisit();
      setInterval(pingVisit, 15000);
    }})();
  </script>
</body>
</html>"""
