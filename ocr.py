
import re
from pathlib import Path
def extract_text_from_file(path):
 p=Path(path)
 if p.suffix.lower()==".pdf":
  try:
   import pdfplumber
   with pdfplumber.open(path) as pdf:text="\n".join(page.extract_text() or "" for page in pdf.pages)
   if len(text.strip())>80:return text
  except Exception:pass
  from pdf2image import convert_from_path
  import pytesseract
  return "\n".join(pytesseract.image_to_string(im,config="--psm 6") for im in convert_from_path(path,dpi=250))
 from PIL import Image,ImageOps,ImageEnhance
 import pytesseract
 im=Image.open(path).convert("L");im=ImageOps.autocontrast(im);im=ImageEnhance.Contrast(im).enhance(1.6)
 return pytesseract.image_to_string(im,config="--psm 6")
def parse_price_list(text):
 rows=[];category="";code=""
 for raw in text.splitlines():
  line=re.sub(r"\s+"," ",raw).strip()
  if not line:continue
  cm=re.search(r"\b(?:CODE|DISC(?:OUNT)?\s*CODE)\s*[:\-]?\s*(\d{1,3})\b",line,re.I)
  if cm:code=cm.group(1)
  if re.search(r"\b(BALL VALVES|GATE VALVES|BUTTERFLY VALVES|PIPE FITTINGS)\b",line,re.I):category=line
  m=re.match(r"^(.+?)\s+((?:\d+\s*/\s*\d+|\d+(?:\.\d+)?)(?:\s*(?:INCH|IN|MM|CM|M|\"|'))?)\s+(?:₹|RS\.?\s*)?(\d+(?:\.\d{1,2})?)$",line,re.I)
  if m:
   name,size,price=m.groups()
   if len(name)>2 and not re.search(r"^(SIZE|MRP|TOTAL|RATE)$",name,re.I):
    rows.append(dict(product_name=name,category=category,size=size,bill_price=float(price),discount_code=code,purchase_discount=None,retail_increase=None))
   continue
  m=re.match(r"^(.+?)\s+(?:MRP|BILL\s*PRICE)\s*[:\-]?\s*(\d+(?:\.\d{1,2})?)$",line,re.I)
  if m:rows.append(dict(product_name=m.group(1),category=category,size="",bill_price=float(m.group(2)),discount_code=code,purchase_discount=None,retail_increase=None))
 return rows
