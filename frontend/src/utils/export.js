import { exportReport } from '../services/api';

function slugify(value) {
  return String(value || 'report')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60) || 'report';
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  // Give the browser a moment to start the download before revoking.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Download a saved report's server-generated JSON export.
 * Falls back to the in-memory report_data for unsaved previews.
 */
export async function downloadReportJson(report, id = report?.id) {
  if (id != null) {
    const response = await exportReport(id);
    const disposition = response.headers['content-disposition'] || '';
    const match = disposition.match(/filename="?([^";]+)"?/i);
    const filename = match ? match[1] : `${slugify(report?.title)}-${id}.json`;
    const blob = response.data instanceof Blob
      ? response.data
      : new Blob([JSON.stringify(response.data, null, 2)], {
          type: 'application/json;charset=utf-8',
        });
    triggerDownload(blob, filename);
    return filename;
  }

  const payload = report?.report_data || report;
  const json = JSON.stringify(payload, null, 2);
  const filename = `${slugify(report?.title || payload?.title)}.json`;
  triggerDownload(
    new Blob([json], { type: 'application/json;charset=utf-8' }),
    filename
  );
  return filename;
}

/** Open the browser print dialog so the user can choose "Save as PDF". */
export function printReportToPdf() {
  if (typeof window === 'undefined' || typeof window.print !== 'function') {
    throw new Error('Browser printing is not available.');
  }
  window.print();
}
