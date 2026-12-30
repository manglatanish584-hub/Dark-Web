import { beforeEach, describe, expect, it, vi } from 'vitest';
import { downloadReportJson, printReportToPdf } from './export';
import { exportReport } from '../services/api';

vi.mock('../services/api', () => ({ exportReport: vi.fn() }));

describe('Report export utilities', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.useRealTimers();
    delete URL.createObjectURL;
    delete URL.revokeObjectURL;
  });

  it('downloads the server JSON export using the Content-Disposition filename', async () => {
    const blob = new Blob(['{"id":101,"title":"Fictional Snapshot"}'], {
      type: 'application/json',
    });
    exportReport.mockResolvedValue({
      data: blob,
      headers: { 'content-disposition': 'attachment; filename="server-export-101.json"' },
    });

    const createObjectURL = vi.fn(() => 'blob:mock');
    const revokeObjectURL = vi.fn();
    URL.createObjectURL = createObjectURL;
    URL.revokeObjectURL = revokeObjectURL;

    const clicked = [];
    const originalClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function mockClick() {
      clicked.push({ href: this.href, download: this.download });
    };
    try {
      const filename = await downloadReportJson({ id: 101, title: 'Fictional Snapshot' }, 101);
      expect(exportReport).toHaveBeenCalledWith(101);
      expect(filename).toBe('server-export-101.json');
      expect(createObjectURL).toHaveBeenCalledWith(blob);
      expect(clicked).toEqual([{ href: 'blob:mock', download: 'server-export-101.json' }]);
    } finally {
      HTMLAnchorElement.prototype.click = originalClick;
    }
  });

  it('falls back to an in-memory JSON blob for unsaved previews', async () => {
    const createObjectURL = vi.fn(() => 'blob:preview');
    URL.createObjectURL = createObjectURL;
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

    const filename = await downloadReportJson({
      title: 'Unsaved Preview',
      report_data: { summary: { actor_count: 1 } },
    });

    expect(exportReport).not.toHaveBeenCalled();
    expect(filename).toBe('unsaved-preview.json');
    const blob = createObjectURL.mock.calls[0][0];
    expect(blob).toBeInstanceOf(Blob);
    expect(JSON.parse(await blob.text())).toEqual({ summary: { actor_count: 1 } });
  });

  it('opens the browser print dialog for Print-to-PDF', () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => {});
    printReportToPdf();
    expect(print).toHaveBeenCalledTimes(1);
  });
});
