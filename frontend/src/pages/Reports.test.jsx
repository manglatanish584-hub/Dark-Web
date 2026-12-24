import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Reports from './Reports';
import { useAuth } from '../context/AuthContext';
import {
  deleteReport,
  getReport,
  healthCheck,
  listReports,
} from '../services/api';
import { downloadReportJson, printReportToPdf } from '../utils/export';

vi.mock('../context/AuthContext', () => ({ useAuth: vi.fn() }));
vi.mock('../services/api', () => ({
  listReports: vi.fn(),
  getReport: vi.fn(),
  generateReport: vi.fn(),
  exportReport: vi.fn(),
  deleteReport: vi.fn(),
  healthCheck: vi.fn(),
}));
vi.mock('../utils/export', () => ({
  downloadReportJson: vi.fn(),
  printReportToPdf: vi.fn(),
}));

const DISCLAIMER =
  'Graph connections are possible associations only, NOT proof of identity or confirmed attribution.';

const MOCK_REPORT = {
  id: 101,
  title: 'Fictional Snapshot',
  report_type: 'full_snapshot',
  data_classification: 'simulated',
  created_by_username: 'staff_user',
  created_at: '2026-12-24T10:00:00Z',
  disclaimer: DISCLAIMER,
  report_data: {
    title: 'Fictional Snapshot',
    summary: { actor_count: 1, indicator_count: 2 },
    disclaimer: DISCLAIMER,
  },
};

function renderReports({ isStaff = true } = {}) {
  useAuth.mockReturnValue({
    isAuthenticated: true,
    isStaff,
    user: { id: 1, username: isStaff ? 'staff_user' : 'analyst_user', is_staff: isStaff },
  });
  return render(<Reports />);
}

describe('Reports', () => {
  it('shows a loading state while saved reports are fetched', () => {
    listReports.mockReturnValue(new Promise(() => {}));
    healthCheck.mockResolvedValue({});
    renderReports();
    expect(screen.getByText('Loading saved reports...')).toBeInTheDocument();
  });

  it('shows an empty state when no saved reports exist', async () => {
    listReports.mockResolvedValue({ data: { results: [], count: 0 } });
    healthCheck.mockResolvedValue({});
    renderReports();
    expect(await screen.findByText('No saved reports yet')).toBeInTheDocument();
  });

  it('displays saved reports in the library', async () => {
    listReports.mockResolvedValue({ data: { results: [MOCK_REPORT], count: 1 } });
    healthCheck.mockResolvedValue({});
    renderReports();
    expect(await screen.findByText('Fictional Snapshot')).toBeInTheDocument();
    expect(screen.getByText('staff_user')).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'Full Snapshot' })).toBeInTheDocument();
  });

  it('handles API errors with a retry option', async () => {
    listReports.mockRejectedValue(new Error('Network Error'));
    healthCheck.mockResolvedValue({});
    renderReports();
    expect(await screen.findByText('Unable to load saved reports')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry/i })).toBeInTheDocument();
  });

  it('displays the non-attribution disclaimer when opening a report', async () => {
    listReports.mockResolvedValue({ data: { results: [MOCK_REPORT], count: 1 } });
    getReport.mockResolvedValue({ data: MOCK_REPORT });
    healthCheck.mockResolvedValue({});
    renderReports();

    fireEvent.click(await screen.findByTitle('View report'));
    expect(await screen.findByText(/Non-attribution disclaimer/i)).toBeInTheDocument();
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument();
  });

  it('shows generate and delete actions for staff', async () => {
    listReports.mockResolvedValue({ data: { results: [MOCK_REPORT], count: 1 } });
    healthCheck.mockResolvedValue({});
    renderReports({ isStaff: true });

    expect(await screen.findByText('Fictional Snapshot')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Generate Report/i })).toBeInTheDocument();
    expect(screen.getByTitle('Delete report')).toBeInTheDocument();
  });

  it('hides generate and delete actions for non-staff users', async () => {
    listReports.mockResolvedValue({ data: { results: [MOCK_REPORT], count: 1 } });
    healthCheck.mockResolvedValue({});
    renderReports({ isStaff: false });

    expect(await screen.findByText('Fictional Snapshot')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Generate Report/i })).not.toBeInTheDocument();
    expect(screen.queryByTitle('Delete report')).not.toBeInTheDocument();
  });

  it('exports JSON and opens print-to-PDF from the preview', async () => {
    listReports.mockResolvedValue({ data: { results: [MOCK_REPORT], count: 1 } });
    getReport.mockResolvedValue({ data: MOCK_REPORT });
    downloadReportJson.mockResolvedValue('fictional-snapshot-101.json');
    healthCheck.mockResolvedValue({});
    renderReports({ isStaff: true });

    fireEvent.click(await screen.findByTitle('View report'));
    fireEvent.click(await screen.findByRole('button', { name: 'Export JSON' }));
    await waitFor(() =>
      expect(downloadReportJson).toHaveBeenCalledWith(MOCK_REPORT, MOCK_REPORT.id)
    );
    fireEvent.click(screen.getByRole('button', { name: 'Print / Save PDF' }));
    expect(printReportToPdf).toHaveBeenCalledTimes(1);
  });

  it('deletes a saved report only after confirmation', async () => {
    window.confirm = vi.fn(() => true);
    listReports
      .mockResolvedValueOnce({ data: { results: [MOCK_REPORT], count: 1 } })
      .mockResolvedValueOnce({ data: { results: [], count: 0 } });
    deleteReport.mockResolvedValue({ status: 204 });
    healthCheck.mockResolvedValue({});
    renderReports({ isStaff: true });

    fireEvent.click(await screen.findByTitle('Delete report'));
    await waitFor(() => expect(deleteReport).toHaveBeenCalledWith(101));
    expect(await screen.findByText('No saved reports yet')).toBeInTheDocument();
  });
});
