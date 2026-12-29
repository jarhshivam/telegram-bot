import io
import os
import zipfile
from PIL import Image
from docx import Document
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors


def _parse_page_spec(spec: str, total_pages: int) -> list[int]:
  """Parses '1-3, 5, reverse' into 0-based page indices."""
  raw = (spec or "").strip().lower()
  if not raw or raw == "all":
    return list(range(total_pages))
  if raw == "reverse":
    return list(range(total_pages - 1, -1, -1))
  indices: list[int] = []
  for part in raw.split(","):
    part = part.strip()
    if not part:
      continue
    if "-" in part:
      a_s, b_s = part.split("-", 1)
      a = max(1, int(a_s.strip()))
      b = min(total_pages, int(b_s.strip()))
      step = 1 if a <= b else -1
      for p in range(a, b + step, step):
        indices.append(p - 1)
    else:
      p = int(part)
      if 1 <= p <= total_pages:
        indices.append(p - 1)
  return indices


def _make_stamp_page(width: float, height: float, text: str = "", page_label: str = ""):
  buf = io.BytesIO()
  c = canvas.Canvas(buf, pagesize=(width, height))
  if text:
    c.saveState()
    c.setFillColorRGB(0.45, 0.45, 0.55, alpha=0.28)
    c.setFont("Helvetica-Bold", max(18, min(42, int(width / 14))))
    c.translate(width / 2.0, height / 2.0)
    c.rotate(35)
    c.drawCentredString(0, 0, text[:60])
    c.restoreState()
  if page_label:
    c.saveState()
    c.setFillColorRGB(0.25, 0.25, 0.35)
    c.setFont("Helvetica", 10)
    c.drawRightString(width - 28, 20, page_label)
    c.restoreState()
  c.save()
  buf.seek(0)
  return PdfReader(buf).pages[0]


def process_pdf_tool(
    input_paths: list[str],
    output_path: str,
    operation: str,
    params: dict | None = None,
) -> dict:
  """Executes multi-PDF merge, back-to-back interleave, split, edit, compress, Word<->PDF, and security ops."""
  p = params or {}
  op = (operation or "").strip().lower()
  if not input_paths and op != "text_to_pdf":
    raise ValueError("At least one input file is required.")

  if op == "merge":
    writer = PdfWriter()
    for path in input_paths:
      reader = PdfReader(path)
      if reader.is_encrypted and p.get("password"):
        reader.decrypt(str(p.get("password")))
      for page in reader.pages:
        writer.add_page(page)
    with open(output_path, "wb") as f:
      writer.write(f)
    return {"output_path": output_path, "pages": len(writer.pages), "size_bytes": os.path.getsize(output_path)}

  if op == "interleave":
    if len(input_paths) < 2:
      raise ValueError("Back-to-back interleave requires 2 PDF files (front + back).")
    r1 = PdfReader(input_paths[0])
    r2 = PdfReader(input_paths[1])
    writer = PdfWriter()
    p2_pages = list(r2.pages)
    if str(p.get("reverse_second", "")).lower() in ("1", "true", "yes"):
      p2_pages.reverse()
    max_len = max(len(r1.pages), len(p2_pages))
    for i in range(max_len):
      if i < len(r1.pages):
        writer.add_page(r1.pages[i])
      if i < len(p2_pages):
        writer.add_page(p2_pages[i])
    with open(output_path, "wb") as f:
      writer.write(f)
    return {"output_path": output_path, "pages": len(writer.pages), "size_bytes": os.path.getsize(output_path)}

  if op == "images_to_pdf":
    pil_imgs = []
    for path in input_paths:
      with Image.open(path) as im:
        pil_imgs.append(im.convert("RGB"))
    if not pil_imgs:
      raise ValueError("No valid images provided.")
    pil_imgs[0].save(output_path, "PDF", resolution=150.0, save_all=True, append_images=pil_imgs[1:])
    return {"output_path": output_path, "pages": len(pil_imgs), "size_bytes": os.path.getsize(output_path)}

  if op == "text_to_pdf":
    text = str(p.get("text") or "").strip()
    if not text and input_paths and os.path.exists(input_paths[0]):
      with open(input_paths[0], "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    if not text:
      text = "Reel Downloader By Shivam — Document Export"
    doc = SimpleDocTemplate(output_path, pagesize=letter, rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
    styles = getSampleStyleSheet()
    story = []
    title_txt = str(p.get("title") or "").strip()
    if title_txt:
      story.append(Paragraph(title_txt.replace("&", "&amp;").replace("<", "&lt;"), styles["Title"]))
      story.append(Spacer(1, 12))
    for line in text.splitlines():
      clean = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
      story.append(Paragraph(clean or "&nbsp;", styles["Normal"]))
      story.append(Spacer(1, 5))
    doc.build(story)
    return {"output_path": output_path, "size_bytes": os.path.getsize(output_path)}

  if op == "word_to_pdf":
    docx_doc = Document(input_paths[0])
    doc = SimpleDocTemplate(output_path, pagesize=letter, rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
    styles = getSampleStyleSheet()
    story = []
    for para in docx_doc.paragraphs:
      txt = (para.text or "").strip()
      if not txt:
        story.append(Spacer(1, 6))
        continue
      escaped = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
      sname = (para.style.name or "").lower()
      style = styles["Heading1"] if "heading 1" in sname else (styles["Heading2"] if "heading" in sname else styles["Normal"])
      story.append(Paragraph(escaped, style))
      story.append(Spacer(1, 6))
    for tbl in docx_doc.tables:
      data = [[(cell.text or "").strip()[:120] for cell in row.cells] for row in tbl.rows]
      if data:
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story.append(Spacer(1, 8))
        story.append(t)
        story.append(Spacer(1, 8))
    if not story:
      story.append(Paragraph("(Empty Word document)", styles["Normal"]))
    doc.build(story)
    return {"output_path": output_path, "size_bytes": os.path.getsize(output_path)}

  if op == "pdf_to_word":
    reader = PdfReader(input_paths[0])
    if reader.is_encrypted and p.get("password"):
      reader.decrypt(str(p.get("password")))
    docx_doc = Document()
    title_txt = str(p.get("title") or "").strip()
    if title_txt:
      docx_doc.add_heading(title_txt, level=1)
    for idx, page in enumerate(reader.pages, start=1):
      txt = (page.extract_text() or "").strip()
      docx_doc.add_heading(f"Page {idx}", level=2)
      for para_line in (txt.splitlines() or ["[No extractable text on this page]"]):
        if para_line.strip():
          docx_doc.add_paragraph(para_line.strip())
    docx_doc.save(output_path)
    return {"output_path": output_path, "pages": len(reader.pages), "size_bytes": os.path.getsize(output_path)}

  # Single-PDF editing operations
  src = input_paths[0]
  reader = PdfReader(src)
  if reader.is_encrypted and p.get("password"):
    reader.decrypt(str(p.get("password")))
  total = len(reader.pages)

  if op == "inspect":
    meta = {str(k): str(v) for k, v in (reader.metadata or {}).items()}
    sample_text = "\n".join((reader.pages[i].extract_text() or "")[:400] for i in range(min(3, total)))
    return {
        "metadata": {
            "pages": total,
            "is_encrypted": reader.is_encrypted,
            "file_size_bytes": os.path.getsize(src),
            "pdf_metadata": meta,
            "text_preview": sample_text[:1500],
        }
    }

  if op == "split_zip":
    zip_path = output_path if output_path.endswith(".zip") else os.path.splitext(output_path)[0] + ".zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
      for i, page in enumerate(reader.pages, start=1):
        w = PdfWriter()
        w.add_page(page)
        buf = io.BytesIO()
        w.write(buf)
        zf.writestr(f"page_{i:03d}.pdf", buf.getvalue())
    return {"output_path": zip_path, "pages": total, "size_bytes": os.path.getsize(zip_path)}

  writer = PdfWriter()

  if op in ("split", "extract", "reorder"):
    indices = _parse_page_spec(str(p.get("pages") or "all"), total)
    if not indices:
      raise ValueError("No valid pages matched page specification.")
    for idx in indices:
      writer.add_page(reader.pages[idx])
  elif op == "delete_pages":
    remove_set = set(_parse_page_spec(str(p.get("pages") or ""), total))
    kept = [i for i in range(total) if i not in remove_set]
    if not kept:
      raise ValueError("Cannot delete all pages from PDF.")
    for idx in kept:
      writer.add_page(reader.pages[idx])
  elif op == "rotate":
    deg = int(p.get("degrees") or 90)
    target_set = set(_parse_page_spec(str(p.get("pages") or "all"), total))
    for i, page in enumerate(reader.pages):
      w_page = writer.add_page(page)
      if i in target_set:
        w_page.rotate(deg)
  elif op in ("watermark", "page_numbers", "stamp"):
    wm_text = str(p.get("watermark") or ("SHIVAM DEVELOPER" if op == "watermark" else "")).strip()
    add_nums = op in ("page_numbers", "stamp") or str(p.get("page_numbers", "")).lower() in ("1", "true", "yes")
    for i, page in enumerate(reader.pages, start=1):
      w_page = writer.add_page(page)
      mb = w_page.mediabox
      w_pt = float(mb.width)
      h_pt = float(mb.height)
      lbl = f"Page {i} of {total}" if add_nums else ""
      stamp = _make_stamp_page(w_pt, h_pt, text=wm_text, page_label=lbl)
      w_page.merge_page(stamp)
  elif op == "compress":
    for page in reader.pages:
      w_page = writer.add_page(page)
      w_page.compress_content_streams()
  elif op == "protect":
    pwd = str(p.get("new_password") or p.get("password") or "").strip()
    if not pwd:
      raise ValueError("A password is required to protect the PDF.")
    for page in reader.pages:
      writer.add_page(page)
    writer.encrypt(pwd)
  elif op == "unlock":
    for page in reader.pages:
      writer.add_page(page)
  elif op == "edit_metadata":
    for page in reader.pages:
      writer.add_page(page)
    existing = dict(reader.metadata or {})
    if p.get("title"):
      existing["/Title"] = str(p["title"])
    if p.get("author"):
      existing["/Author"] = str(p["author"])
    if p.get("subject"):
      existing["/Subject"] = str(p["subject"])
    existing.setdefault("/Producer", "Reel Downloader By Shivam PDF Studio")
    writer.add_metadata(existing)
  else:
    raise ValueError(f"Unsupported PDF/Word operation: {op}")

  with open(output_path, "wb") as f:
    writer.write(f)
  return {"output_path": output_path, "pages": len(writer.pages), "size_bytes": os.path.getsize(output_path)}
