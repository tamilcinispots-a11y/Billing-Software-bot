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


## Render deployment (Docker Web Service)
- Create a **Web Service** from this repository and use the included `render.yaml` Blueprint.
- Set `BOT_TOKEN` and `ADMIN_ID` in Render Environment. `ADMIN_ID` must be your numeric Telegram user ID.
- The app starts its HTTP health server on `0.0.0.0:$PORT` before SQLite initialization and Telegram polling. Configure Render health check path as `/health`.
- Keep only one running service/instance for this bot: Telegram long polling must not be started by multiple instances with the same token.
- The Free web service has an ephemeral filesystem. SQLite data, uploaded source files, and generated Excel files can be lost on restart, redeploy, or spin-down. Free web services cannot attach persistent disks. The service can spin down after 15 minutes without inbound HTTP traffic and may restart; therefore Free is not suitable for guaranteed 24/7 Telegram polling or durable price-list history.
- For durable operation, use a paid Render service with a persistent disk (or migrate SQLite and file storage to durable external services). A paid always-on instance is needed if continuous Telegram polling is required.

## Admin-only access
Every registered command, callback query, uploaded photo/document, plain text update, and unknown command is checked against `ADMIN_ID`. If `ADMIN_ID` is missing or invalid, the bot rejects updates and logs a configuration error.
