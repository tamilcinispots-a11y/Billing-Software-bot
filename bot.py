
import os, json, sqlite3, logging
from functools import wraps
from pathlib import Path
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from ocr import extract_text_from_file, parse_price_list
from pricing import calculate_prices
from compare import compare_lists

TOKEN=os.getenv("BOT_TOKEN")
ADMIN_ID_RAW=os.getenv("ADMIN_ID", "").strip()
try:
 ADMIN_ID=int(ADMIN_ID_RAW)
except (TypeError, ValueError):
 ADMIN_ID=None

# Every Telegram update handler is protected by this check.
def admin_only(fn):
 @wraps(fn)
 async def wrapped(update, context):
  user=update.effective_user
  if ADMIN_ID is None:
   logging.error("ADMIN_ID is missing or invalid; rejecting all users")
   if update.callback_query:
    await update.callback_query.answer("Bot configuration error. Contact admin.", show_alert=True)
   elif update.effective_message:
    await update.effective_message.reply_text("⚠️ Bot configuration error. Admin ID set செய்யப்படவில்லை.")
   return
  if not user or user.id != ADMIN_ID:
   if update.callback_query:
    await update.callback_query.answer("⛔ This is a private bot.", show_alert=True)
   elif update.effective_message:
    await update.effective_message.reply_text("⛔ This is a private bot. நீங்கள் இந்த Bot-ஐ பயன்படுத்த அனுமதி இல்லை.")
   return
  return await fn(update, context)
 return wrapped
DB=os.getenv("DB_PATH","data/bot.sqlite3")
UPLOAD=Path(os.getenv("UPLOAD_DIR","data/uploads"))
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
MENU=InlineKeyboardMarkup([
 [InlineKeyboardButton("📤 Upload Price List",callback_data="upload"),InlineKeyboardButton("⚙️ Discount Settings",callback_data="discount")],
 [InlineKeyboardButton("📁 Previous Excel",callback_data="previous"),InlineKeyboardButton("🔄 Update Existing Rate List",callback_data="update")],
 [InlineKeyboardButton("ℹ️ Help / Instructions",callback_data="help")]])
REVIEW=InlineKeyboardMarkup([
 [InlineKeyboardButton("✏️ Edit Product / Rate",callback_data="edit"),InlineKeyboardButton("➕ Add Product",callback_data="add")],
 [InlineKeyboardButton("🗑 Remove Product Group",callback_data="remove_group"),InlineKeyboardButton("➖ Remove Size",callback_data="remove_size")],
 [InlineKeyboardButton("✅ Confirm & Create Excel",callback_data="confirm"),InlineKeyboardButton("💾 Save Progress",callback_data="save")],
 [InlineKeyboardButton("⬅️ Back",callback_data="back"),InlineKeyboardButton("🏠 Main Menu",callback_data="home"),InlineKeyboardButton("❌ Cancel",callback_data="cancel")]])

def con(): 
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
 Path(DB).parent.mkdir(parents=True,exist_ok=True)
 with con() as c:
  c.execute("CREATE TABLE IF NOT EXISTS settings(code TEXT PRIMARY KEY,category TEXT,purchase_discount REAL,retail_increase REAL)")
  c.execute("CREATE TABLE IF NOT EXISTS users(uid INTEGER PRIMARY KEY,state TEXT,original TEXT,app TEXT)")
  c.execute("CREATE TABLE IF NOT EXISTS products(uid INTEGER,name TEXT,category TEXT,size TEXT,bill REAL,code TEXT,pd REAL,ri REAL,cost REAL,sale REAL,PRIMARY KEY(uid,name,size))")
  c.execute("INSERT OR IGNORE INTO settings VALUES('24','BALL VALVES',28,NULL)")
  c.execute("INSERT OR IGNORE INTO settings VALUES('1','DG ISI G.I. PIPE FITTINGS',15,NULL)")
  c.execute("INSERT OR IGNORE INTO settings VALUES('28','GATE VALVES',NULL,NULL)")
def state(uid):
 with con() as c:r=c.execute("SELECT state FROM users WHERE uid=?",(uid,)).fetchone()
 return json.loads(r[0]) if r and r[0] else {}
def putstate(uid,s):
 with con() as c:c.execute("INSERT INTO users(uid,state) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET state=excluded.state",(uid,json.dumps(s)))
def settings():
 with con() as c:return [dict(r) for r in c.execute("SELECT * FROM settings ORDER BY code")]
def save_rows(uid,rows):
 with con() as c:
  c.execute("DELETE FROM products WHERE uid=?",(uid,))
  for r in rows:c.execute("INSERT OR REPLACE INTO products VALUES(?,?,?,?,?,?,?,?,?,?)",(uid,r.get("product_name",""),r.get("category",""),r.get("size",""),r.get("bill_price"),r.get("discount_code",""),r.get("purchase_discount"),r.get("retail_increase"),r.get("cost_price"),r.get("sale_price")))
def format_rows(rows):
 return "\n".join(f'{i}. {r["product_name"]} {r.get("size","")} — '+("Bill Price missing" if r.get("bill_price") is None else f'₹{r["bill_price"]:g}')+f' | {r.get("category","")}' for i,r in enumerate(rows,1)) or "Product list காலியாக உள்ளது."
@admin_only
async def start(u,c): await u.message.reply_text("வணக்கம்! Supplier Price List Bot\nMain Menu-ல் Option தேர்வு செய்யுங்கள்.",reply_markup=MENU)
@admin_only
async def help_cmd(u,c): await u.message.reply_text("பல JPG/PNG/PDF files upload செய்து /process அனுப்புங்கள். OCR list review செய்து Confirm செய்யுங்கள்.\n\n/enter_discount\n/set_discount CODE PURCHASE% RETAIL%\n/add_discount CODE CATEGORY NAME\n/delete_discount CODE\n/set_price PRODUCT | SIZE | PRICE\n/edit_product OLD | SIZE | NEW | NEW SIZE | PRICE\n/add_product NAME | CATEGORY | SIZE | PRICE | CODE\n/remove_group PRODUCT NAME\n/remove_size NAME | SIZE\n/cancel")
@admin_only
async def cancel(u,c): putstate(u.effective_user.id,{}); c.user_data.clear(); await u.effective_message.reply_text("Cancelled.",reply_markup=MENU)
async def discount_view(m):
 lines=["⚙️ Discount Settings","Code | Category | Purchase Discount | Retail Increase"]
 for r in settings():lines.append(f'{r["code"]} | {r["category"]} | {r["purchase_discount"] if r["purchase_discount"] is not None else "Not set"}% | {r["retail_increase"] if r["retail_increase"] is not None else "Not set"}%')
 lines.append("\n/set_discount CODE PURCHASE% RETAIL%")
 await m.reply_text("\n".join(lines))
@admin_only
async def enter_discount(u,c): await discount_view(u.effective_message)
@admin_only
async def set_discount(u,c):
 if len(c.args)!=3:return await u.message.reply_text("Format: /set_discount CODE PURCHASE% RETAIL%")
 try:pd,ri=map(float,c.args[1:])
 except:return await u.message.reply_text("Percentage numeric value வேண்டும்.")
 with con() as x:x.execute("UPDATE settings SET purchase_discount=?,retail_increase=? WHERE code=?",(pd,ri,c.args[0]))
 await discount_view(u.message)
@admin_only
async def add_discount(u,c):
 if len(c.args)<2:return await u.message.reply_text("Format: /add_discount CODE CATEGORY NAME")
 with con() as x:x.execute("INSERT OR IGNORE INTO settings(code,category) VALUES(?,?)",(c.args[0]," ".join(c.args[1:])))
 await discount_view(u.message)
@admin_only
async def delete_discount(u,c):
 if len(c.args)!=1:return await u.message.reply_text("Format: /delete_discount CODE")
 with con() as x:x.execute("DELETE FROM settings WHERE code=?",(c.args[0],))
 await discount_view(u.message)
@admin_only
async def callback(u,c):
 q=u.callback_query;await q.answer();uid=q.from_user.id;s=state(uid)
 if q.data in ("upload","update"):
  putstate(uid,{"mode":"upload","files":[],"update":q.data=="update"})
  await q.message.reply_text("JPG / PNG / PDF files அனுப்புங்கள். எல்லாம் முடிந்ததும் /process.")
 elif q.data=="discount":await discount_view(q.message)
 elif q.data=="help":await q.message.reply_text("Files upload செய்து /process. Discount: /enter_discount")
 elif q.data=="home":await q.message.reply_text("Main Menu",reply_markup=MENU)
 elif q.data=="cancel":putstate(uid,{});await q.message.reply_text("Cancelled",reply_markup=MENU)
 elif q.data=="previous":
  with con() as x:r=x.execute("SELECT original,app FROM users WHERE uid=?",(uid,)).fetchone()
  if r and r["original"]:await q.message.reply_text("Previous Excel:",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Download Original Excel",callback_data="dl_o"),InlineKeyboardButton("Download for App",callback_data="dl_a")]]))
  else:await q.message.reply_text("Previous Excel இல்லை.")
 elif q.data in ("dl_o","dl_a"):await send_file(uid,q.message,"original" if q.data=="dl_o" else "app")
 elif q.data=="confirm":
  rows=s.get("rows",[])
  if not rows:return await q.message.reply_text("Product rows இல்லை.")
  if any(r.get("bill_price") is None for r in rows):return await q.message.reply_text("MRP/Bill Price இல்லாத item-க்கு /set_price PRODUCT | SIZE | PRICE மூலம் rate கொடுங்கள்.")
  if any(r.get("purchase_discount") is None or r.get("retail_increase") is None for r in rows):return await q.message.reply_text("Discount settings முழுமையில்லை. /enter_discount-ல் Purchase Discount மற்றும் Retail Increase set செய்யுங்கள்.")
  await exports(uid,rows)
  await q.message.reply_text("✅ Final Result – இரண்டு Excel options:",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📥 Download Original Excel",callback_data="dl_o")],[InlineKeyboardButton("📥 Download for App",callback_data="dl_a")],[InlineKeyboardButton("🏠 Main Menu",callback_data="home")]]))
 elif q.data=="save":save_rows(uid,s.get("rows",[]));await q.message.reply_text("Progress saved.")
 elif q.data=="back":await q.message.reply_text(format_rows(s.get("rows",[])),reply_markup=REVIEW)
 elif q.data in ("edit","add","remove_group","remove_size"):
  tips={"edit":"/edit_product OLD | SIZE | NEW | NEW SIZE | PRICE","add":"/add_product NAME | CATEGORY | SIZE | PRICE | CODE","remove_group":"/remove_group BASE PRODUCT NAME","remove_size":"/remove_size PRODUCT NAME | SIZE"}
  await q.message.reply_text(tips[q.data])
@admin_only
async def receive(u,c):
 uid=u.effective_user.id;s=state(uid)
 if s.get("mode")!="upload":return await u.effective_message.reply_text("Main Menu → Upload Price List தேர்வு செய்யுங்கள்.",reply_markup=MENU)
 m=u.effective_message
 if m.document:
  name=m.document.file_name or "file"
  if not name.lower().endswith((".pdf",".jpg",".jpeg",".png")):return await m.reply_text("PDF/JPG/PNG மட்டும்.")
  f=await m.document.get_file();ext=Path(name).suffix
 elif m.photo:f=await m.photo[-1].get_file();ext=".jpg"
 else:return
 p=UPLOAD/f"{uid}_{datetime.now().timestamp()}{ext}";await f.download_to_drive(custom_path=str(p))
 s.setdefault("files",[]).append(str(p));putstate(uid,s);await m.reply_text(f"File சேர்க்கப்பட்டது ({len(s['files'])}). முடிந்ததும் /process.")
@admin_only
async def process(u,c):
 uid=u.effective_user.id;s=state(uid);paths=s.get("files",[])
 if not paths:return await u.message.reply_text("முதலில் upload செய்யுங்கள்.")
 await u.message.reply_text("OCR நடக்கிறது...")
 rows=[];texts=[]
 for p in paths:
  try:
   t=extract_text_from_file(p);texts.append(t);rows+=parse_price_list(t)
  except Exception as e:logging.exception(e)
 # Deduplicate product+size; conflicting prices are explicitly flagged.
 merged={};conflicts=[]
 for r in rows:
  k=(r["product_name"].casefold(),r["size"].casefold())
  if k in merged and merged[k].get("bill_price")!=r.get("bill_price"):conflicts.append(k)
  else:merged[k]=r
 rows=list(merged.values());sm={x["code"]:x for x in settings()};unknown=[]
 for r in rows:
  z=sm.get(str(r.get("discount_code","")))
  if z:r["purchase_discount"]=z["purchase_discount"];r["retail_increase"]=z["retail_increase"]
  else:unknown.append(r.get("discount_code","unknown"))
 s.update({"mode":"review","rows":rows,"texts":texts,"conflicts":conflicts})
 if s.get("update"):
  with con() as x:old=[dict(a) for a in x.execute("SELECT name AS product_name,category,size,bill AS bill_price FROM products WHERE uid=?",(uid,))]
  s["comparison"]=compare_lists(old,rows)
 putstate(uid,s);save_rows(uid,rows)
 if not rows:return await u.message.reply_text("OCR-ல் structured product rows கிடைக்கவில்லை. தெளிவான PDF/photo தேவை. OCR text:\n"+("\n".join(texts)[:2500] if texts else "No text"))
 note=""
 if unknown:note+="\n⚠️ Unknown Discount Code: "+", ".join(map(str,set(unknown)))
 if any(r.get("purchase_discount") is None or r.get("retail_increase") is None for r in rows):note+="\n⚠️ /enter_discount மூலம் Purchase Discount + Retail Increase configure செய்யுங்கள்."
 if any(r.get("bill_price") is None for r in rows):note+="\n⚠️ MRP இல்லாத product-க்கு Bill Price கேட்கப்படும்; rate guess செய்யப்படாது."
 if conflicts:note+=f"\n⚠️ Conflicting duplicate rates: {len(conflicts)}. Review செய்யுங்கள்."
 if s.get("comparison"):note+="\n"+s["comparison"]["summary"]
 await u.message.reply_text("🧾 OCR Review\n\n"+format_rows(rows)+note,reply_markup=REVIEW)
async def mutate(u,rows):
 s=state(u.effective_user.id);s["rows"]=rows;putstate(u.effective_user.id,s);save_rows(u.effective_user.id,rows)
 await u.message.reply_text("Updated full remaining list:\n\n"+format_rows(rows),reply_markup=REVIEW)
@admin_only
async def set_price(u,c):
 p=" ".join(c.args).split("|")
 if len(p)!=3:return await u.message.reply_text("Format: /set_price PRODUCT | SIZE | PRICE")
 try:v=float(p[2])
 except:return await u.message.reply_text("Price number ஆக வேண்டும்.")
 s=state(u.effective_user.id);rs=s.get("rows",[]);found=False
 for r in rs:
  if r["product_name"].casefold()==p[0].strip().casefold() and r["size"].casefold()==p[1].strip().casefold():r["bill_price"]=v;found=True
 if not found:return await u.message.reply_text("Product/size கிடைக்கவில்லை.")
 await mutate(u,rs)
@admin_only
async def edit_product(u,c):
 p=" ".join(c.args).split("|")
 if len(p)!=5:return await u.message.reply_text("Format: /edit_product OLD | SIZE | NEW | NEW SIZE | PRICE")
 try:v=float(p[4])
 except:return await u.message.reply_text("Price number ஆக வேண்டும்.")
 s=state(u.effective_user.id);rs=s.get("rows",[]);ok=False
 for r in rs:
  if r["product_name"].casefold()==p[0].strip().casefold() and r["size"].casefold()==p[1].strip().casefold():
   r.update(product_name=p[2].strip(),size=p[3].strip(),bill_price=v);ok=True
 if not ok:return await u.message.reply_text("Product/size கிடைக்கவில்லை.")
 await mutate(u,rs)
@admin_only
async def add_product(u,c):
 p=" ".join(c.args).split("|")
 if len(p)!=5:return await u.message.reply_text("Format: /add_product NAME | CATEGORY | SIZE | PRICE | CODE")
 try:v=float(p[3])
 except:return await u.message.reply_text("Price number ஆக வேண்டும்.")
 sm={x["code"]:x for x in settings()};z=sm.get(p[4].strip(),{})
 s=state(u.effective_user.id);rs=s.get("rows",[])
 if any(x["product_name"].casefold()==p[0].strip().casefold() and x["size"].casefold()==p[2].strip().casefold() for x in rs):return await u.message.reply_text("Duplicate Product+Size. Edit செய்யுங்கள்.")
 rs.append({"product_name":p[0].strip(),"category":p[1].strip(),"size":p[2].strip(),"bill_price":v,"discount_code":p[4].strip(),"purchase_discount":z.get("purchase_discount"),"retail_increase":z.get("retail_increase")})
 await mutate(u,rs)
@admin_only
async def remove_group(u,c):
 name=" ".join(c.args).strip();s=state(u.effective_user.id);rs=s.get("rows",[])
 kept=[r for r in rs if r["product_name"].casefold()!=name.casefold()]
 if len(kept)==len(rs):return await u.message.reply_text("Product group கிடைக்கவில்லை.")
 await mutate(u,kept)
@admin_only
async def remove_size(u,c):
 p=" ".join(c.args).split("|")
 if len(p)!=2:return await u.message.reply_text("Format: /remove_size PRODUCT | SIZE")
 s=state(u.effective_user.id);rs=s.get("rows",[]);kept=[r for r in rs if not(r["product_name"].casefold()==p[0].strip().casefold() and r["size"].casefold()==p[1].strip().casefold())]
 if len(kept)==len(rs):return await u.message.reply_text("Product/size கிடைக்கவில்லை.")
 await mutate(u,kept)
def style(ws):
 ws.freeze_panes="A2";ws.auto_filter.ref=ws.dimensions
 for x in ws[1]:x.font=Font(bold=True,color="FFFFFF");x.fill=PatternFill("solid",fgColor="23415E")
 for col in ws.columns:ws.column_dimensions[get_column_letter(col[0].column)].width=min(max(max(len(str(a.value or "")) for a in col)+2,12),40)
async def exports(uid,rows):
 UPLOAD.mkdir(parents=True, exist_ok=True)
 calc=[]
 for r in rows:
  x=dict(r);x.update(calculate_prices(r["bill_price"],r["purchase_discount"],r["retail_increase"]));calc.append(x)
 tag=datetime.now().strftime("%Y%m%d_%H%M%S");orig=str(UPLOAD/f"{uid}_original_{tag}.xlsx");appf=str(UPLOAD/f"{uid}_app_{tag}.xlsx")
 w=Workbook();s=w.active;s.title="Original Details";s.append(["Product Name","Category","Size / Length","Bill Price / MRP","Discount Code","Purchase Discount %","Retail Increase %","Cost Price","Final Retail Rate / Sale Price"])
 for r in calc:s.append([r["product_name"],r["category"],r["size"],r["bill_price"],r["discount_code"],r["purchase_discount"],r["retail_increase"],r["cost_price"],r["sale_price"]])
 style(s)
 st=state(uid).get("comparison")
 if st:
  z=w.create_sheet("Rate Comparison");z.append(["Status","Product","Size","Old Rate","New Rate","Change"])
  for k in ("increased","decreased","added","missing","unchanged"):
   for a in st[k]:z.append([k,a.get("product_name"),a.get("size"),a.get("old_price"),a.get("new_price"),a.get("change")])
  style(z)
 w.save(orig)
 w=Workbook();s=w.active;s.title="App Import";s.append(["Item Name","Category","Size/Weight","Quantity","Cost Price","Sale Price","Description","UPC Code"])
 for r in calc:s.append([f'{r["product_name"]} {r["size"]}'.strip(),r["category"],None,None,r["cost_price"],r["sale_price"],None,None])
 style(s);w.save(appf)
 with con() as x:
  x.execute("INSERT INTO users(uid,original,app) VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET original=excluded.original,app=excluded.app",(uid,orig,appf))
 save_rows(uid,calc)
async def send_file(uid,m,which):
 with con() as x:r=x.execute("SELECT original,app FROM users WHERE uid=?",(uid,)).fetchone()
 p=r[which] if r else None
 if not p or not Path(p).exists():return await m.reply_text("Excel இல்லை. Confirm & Create Excel செய்யுங்கள்.")
 with open(p,"rb") as f:await m.reply_document(f,filename=Path(p).name)

@admin_only
async def receive_text(u, c):
 # Plain text has no standalone action in the existing workflow.
 await u.effective_message.reply_text(
  "Main Menu-ல் தேவையான option தேர்வு செய்யுங்கள். Price List upload முடிந்ததும் /process அனுப்புங்கள்.",
  reply_markup=MENU
)

@admin_only
async def unknown_command(u, c):
 await u.effective_message.reply_text("இந்த Command கிடைக்கவில்லை. /help பார்க்கவும்.")

def start_health_server():
 # Start before SQLite initialization and Telegram Application construction.
 from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
 import threading

 class HealthHandler(BaseHTTPRequestHandler):
  def do_GET(self):
   if self.path != "/health":
    self.send_response(404)
    self.end_headers()
    return
   body = b'{"status":"ok"}'
   self.send_response(200)
   self.send_header("Content-Type", "application/json")
   self.send_header("Content-Length", str(len(body)))
   self.end_headers()
   self.wfile.write(body)

  def log_message(self, fmt, *args):
   logging.info("HTTP health server: " + fmt, *args)

 port_raw = os.getenv("PORT", "10000")
 try:
  port = int(port_raw)
  if not 1 <= port <= 65535:
   raise ValueError("PORT outside valid range")
  server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
  server.daemon_threads = True
  thread = threading.Thread(
   target=server.serve_forever,
   name="render-health-server",
   daemon=True
  )
  thread.start()
  logging.info("HTTP health server listening on 0.0.0.0:%s (/health)", port)
  return server
 except Exception:
  logging.exception("Failed to start HTTP health server on PORT=%r", port_raw)
  raise

def main():
 # Render must see an open port before any database or Telegram startup work.
 health_server = start_health_server()
 try:
  if not TOKEN:
   raise RuntimeError("BOT_TOKEN environment variable is required")
  if ADMIN_ID is None or ADMIN_ID <= 0:
   raise RuntimeError("ADMIN_ID environment variable is required and must be your numeric Telegram user ID")

  UPLOAD.mkdir(parents=True, exist_ok=True)
  logging.info("Initializing SQLite database at %s", DB)
  init()
  logging.info("Building Telegram application")
  app = Application.builder().token(TOKEN).build()

  for cmd, fn in [
   ("start", start), ("help", help_cmd), ("cancel", cancel),
   ("process", process), ("enter_discount", enter_discount),
   ("set_discount", set_discount), ("add_discount", add_discount),
   ("delete_discount", delete_discount), ("set_price", set_price),
   ("edit_product", edit_product), ("add_product", add_product),
   ("remove_group", remove_group), ("remove_size", remove_size)
  ]:
   app.add_handler(CommandHandler(cmd, fn))

  # All callbacks, uploaded media, plain text, and unknown commands are guarded.
  app.add_handler(CallbackQueryHandler(callback))
  app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, receive))
  app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text))
  app.add_handler(MessageHandler(filters.COMMAND, unknown_command))

  logging.info("Starting the single Telegram polling instance")
  app.run_polling(drop_pending_updates=True, close_loop=True)
 except Exception:
  logging.exception("RateMaster Bot startup/runtime failure")
  raise
 finally:
  logging.info("Stopping HTTP health server")
  health_server.shutdown()
  health_server.server_close()

if __name__ == "__main__":
 main()
