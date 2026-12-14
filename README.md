# Supplier Price List Telegram Bot

## Two final Excel downloads
- **Download Original Excel**: full product/category/size, Bill Price/MRP, Discount Code, Purchase Discount %, Retail Increase %, Cost Price, Sale Price; update uploads include a Rate Comparison sheet.
- **Download for App**: exactly 8 columns in order: Item Name, Category, Size/Weight, Quantity, Cost Price, Sale Price, Description, UPC Code. Size/Weight, Quantity, Description and UPC Code cells are blank. No serial number or extra columns.

## Pricing
MRP is Bill Price. Missing MRP/Bill Price must be entered; no guessing. Cost Price = Bill Price × (1 − Purchase Discount% / 100). Sale Price = Cost Price × (1 + Retail Increase% / 100). Percentages are configured separately per code.
Seeded mappings: Code 24 BALL VALVES purchase discount 28%; Code 1 DG ISI G.I. PIPE FITTINGS 15%; Code 28 GATE VALVES unset. Retail Increase is unset for all codes until configured.

## Run
Install Python 3.11, Tesseract OCR, and Poppler (scanned PDFs); `pip install -r requirements.txt`; set `BOT_TOKEN`; run `python bot.py`. Dockerfile and Render worker template are included. Use persistent storage.

## Commands
/start /process /enter_discount /set_discount CODE PURCHASE% RETAIL% /add_discount CODE CATEGORY NAME /delete_discount CODE /set_price PRODUCT | SIZE | PRICE /edit_product OLD | SIZE | NEW | NEW SIZE | PRICE /add_product NAME | CATEGORY | SIZE | PRICE | CODE /remove_group BASE PRODUCT NAME /remove_size NAME | SIZE /cancel

## OCR warning
This build uses a conservative text-line parser. Supplier price lists with grid/matrix tables (product rows × size columns) need a layout-specific parser validated against original high-resolution supplier images/PDFs. OCR does not reliably map every matrix cell by itself. Review all extracted rows; no missing price is guessed.
