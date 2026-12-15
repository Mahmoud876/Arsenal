import QRCode from "qrcode";
import type { Item } from "@/types/inventory";

const escapeHtml = (s: string) =>
  s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

/**
 * Opens a print-ready page of QR labels. The QR content is the JSON the kiosk
 * scanner reads: {"serial": "...", "category": "..."}.
 */
export async function printLabels(items: Item[]) {
  // Open the window first, while still inside the click, so pop-up blockers allow it.
  const win = window.open("", "_blank");
  if (!win) throw new Error("The browser blocked the label window. Allow pop-ups for this site.");
  win.document.write("<p style='font-family:sans-serif'>Preparing labels…</p>");

  const labels = await Promise.all(
    items.map(async (item) => {
      const payload = JSON.stringify({ serial: item.serial_number, category: item.type_name });
      const dataUrl = await QRCode.toDataURL(payload, { errorCorrectionLevel: "M", margin: 1, width: 300 });
      return `
        <div class="label">
          <img src="${dataUrl}" alt="QR code for ${escapeHtml(item.serial_number)}" />
          <div class="serial">${escapeHtml(item.serial_number)}</div>
          <div class="type">${escapeHtml(item.type_name)}</div>
        </div>`;
    })
  );

  win.document.open();
  win.document.write(`<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Item labels</title>
<style>
  body { font-family: Arial, sans-serif; margin: 12mm; }
  .sheet { display: grid; grid-template-columns: repeat(auto-fill, 50mm); gap: 6mm; }
  .label { width: 50mm; border: 1px dashed #999; padding: 3mm; text-align: center; break-inside: avoid; }
  .label img { width: 40mm; height: 40mm; }
  .serial { font-family: monospace; font-size: 11pt; font-weight: bold; margin-top: 1mm; word-break: break-all; }
  .type { font-size: 9pt; color: #444; }
  .bar { margin-bottom: 8mm; }
  @media print { .bar { display: none; } body { margin: 0; } }
</style></head>
<body>
  <div class="bar"><button onclick="window.print()">Print</button> ${items.length} label(s)</div>
  <div class="sheet">${labels.join("")}</div>
</body></html>`);
  win.document.close();
}
