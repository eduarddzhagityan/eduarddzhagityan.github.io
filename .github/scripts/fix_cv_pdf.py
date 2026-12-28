import os
import re
import fitz

path = "Eduard_Dzhagityan_CV.pdf"
doc = fitz.open(path)
before = [page.get_text() for page in doc]
target = None

for pno, page in enumerate(doc):
    txt = page.get_text()
    if "Academic articles" in txt and "Monetary or macroprudential policy" in txt:
        target = pno
        break
if target is None:
    raise SystemExit("Required academic article not found; no changes made")

page = doc[target]
lines = []
for block in page.get_text("dict")["blocks"]:
    if "lines" not in block:
        continue
    for line in block["lines"]:
        s = "".join(span["text"] for span in line["spans"])
        if s.strip():
            lines.append({"text": s, "rect": fitz.Rect(line["bbox"])})
lines.sort(key=lambda l: (round(l["rect"].y0, 1), l["rect"].x0))
print("Target page:", target + 1, "of", len(doc))
for n,l in enumerate(lines):
    if ("Monetary or macroprudential" in l["text"] or "Dzhagityan" in l["text"] and "Alekseeva" in l["text"]):
        print("NEAR:", n, repr(l["text"]), str(l["rect"]))

start = None
for i,l in enumerate(lines):
    if "Dzhagityan" in l["text"] and "Alekseeva" in l["text"]:
        vicinity = " ".join(q["text"] for q in lines[i:min(i+4, len(lines))]).lower()
        if "monetary or macroprudential" in vicinity:
            start = i
            break
if start is None:
    raise SystemExit("Could not isolate target authors and title")

end = None
for i in range(start, min(start+8, len(lines))):
    if "Acceptance rate" in lines[i]["text"]:
        end = i
        break
if end is None:
    raise SystemExit("Could not identify original article closing line")
if end - start > 5:
    raise SystemExit("Unexpectedly long target paragraph; aborting")

selected = lines[start:end+1]
print("ORIGINAL ARTICLE:", " ".join(l["text"] for l in selected))
next_y = None
for l in lines[end+1:]:
    if l["rect"].y0 > selected[-1]["rect"].y1 + 2:
        next_y = l["rect"].y0
        break
if next_y is None:
    next_y = selected[-1]["rect"].y1 + 14

words = page.get_text("words")
author_words = [w for w in words if w[4].startswith("Dzhagityan") and abs(w[1] - selected[0]["rect"].y0) < 5]
x0 = min((w[0] for w in author_words), default=selected[0]["rect"].x0)
x1 = max(max(l["rect"].x1 for l in selected), page.rect.x1 - 75)
x1 = min(x1, page.rect.x1 - 35)

for i, l in enumerate(selected):
    left = x0 if i == 0 else l["rect"].x0
    box = fitz.Rect(left - 0.3, l["rect"].y0 - 0.2, min(l["rect"].x1+1, page.rect.x1-25), l["rect"].y1+0.2)
    page.add_redact_annot(box, fill=(1,1,1))
page.apply_redactions(images=0, graphics=0, text=0)

html = """<p><b>Dzhagityan, E., &amp; Alekseeva, M. (2027).</b> Monetary or macroprudential policy: Credit risks of the U.S. systemically important banks revisited. <i>Finance: Theory and Practice</i>, Vol. 31, No. 1, pp. 246–260. DOI: 10.26794/2587-5671-2027-31-1246-260 (<u>Journal Impact Factor: 3.881; Acceptance rate: 40%</u>)</p>"""
css = "p { font-family: 'Liberation Serif'; font-size: 11pt; line-height: 1.07; margin: 0; }"
box = fitz.Rect(x0, selected[0]["rect"].y0-1, x1, next_y-3)
if box.height < 35 or box.width < 250:
    raise SystemExit(f"Insufficient space for replacement: {box}")
spare, scale = page.insert_htmlbox(box, html, css=css, scale_low=0.65)
print("Insert:", "box", str(box), "spare", spare, "scale", scale)
if spare < 0 or scale < 0.78:
    raise SystemExit("Replacement did not fit satisfactorily; no changes saved")
after_page = page.get_text()
for required in ["246", "260", "3.881", "10.26794", "Monetary or macroprudential policy"]:
    if required not in after_page:
        raise SystemExit("Missing after edit: "+required)
if "forthcoming, 2027" in after_page or "4.363" in after_page:
    raise SystemExit("Old bibliographic text remains on target page")

for i, p in enumerate(doc):
    if i != target and p.get_text() != before[i]:
        raise SystemExit(f"Unexpected change in page {i+1}")
out = path + ".updated"
doc.save(out, garbage=3, deflate=True)
doc.close()
os.replace(out, path)
print("SUCCESS: updated only PDF page", target+1)
