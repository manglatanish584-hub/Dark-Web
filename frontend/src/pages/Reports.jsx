import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Download,
  Eye,
  FileText,
  FilePlus2,
  Loader2,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import ReportGeneratorForm from '../components/reports/ReportGeneratorForm';
import ReportPreview from '../components/reports/ReportPreview';
import { useAuth } from '../context/AuthContext';
import { deleteReport, getReport, healthCheck, listReports } from '../services/api';
import { downloadReportJson, printReportToPdf } from '../utils/export';

const TYPE_LABELS = {
  entity_summary: 'Entity Summary',
  activity_summary: 'Activity Summary',
  full_snapshot: 'Full Snapshot',
};

function formatDate(value) {
  if (!value) return '—';
  return String(value).replace('T', ' ').slice(0, 19);
}

function errorMessage(error, fallback) {
  const data = error?.response?.data;
  if (typeof data?.detail === 'string') return data.detail;
  if (data && typeof data === 'object') {
    const details = Object.entries(data)
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`)
      .join(' • ');
    if (details) return details;
  }
  return error?.message || fallback;
}

export default function Reports() {
  const { isStaff } = useAuth();
  const [items, setItems] = useState([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState(null);
  const [typeFilter, setTypeFilter] = useState('');
  const [showForm, setShowForm] = useState(false);

  const [selected, setSelected] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  const loadReports = useCallback(async () => {
    setListLoading(true);
    setListError(null);
    try {
      const params = {};
      if (typeFilter) params.report_type = typeFilter;
      const response = await listReports(params);
      setItems(response.data.results || []);
    } catch (err) {
      setListError(errorMessage(err, 'Unable to load saved reports.'));
      setItems([]);
    } finally {
      setListLoading(false);
    }
  }, [typeFilter]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  // Health check ensures the CSRF cookie exists for session-authenticated writes.
  useEffect(() => {
    healthCheck().catch(() => {});
  }, []);

  const openReport = async (id) => {
    setPreviewLoading(true);
    setPreviewError(null);
    setActionError(null);
    setNotice(null);
    try {
      const response = await getReport(id);
      setSelected({ data: response.data, saved: true });
    } catch (err) {
      setPreviewError(errorMessage(err, 'Unable to open this report.'));
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleGenerated = (data, saved) => {
    setSelected({ data, saved });
    setShowForm(false);
    setActionError(null);
    setNotice(saved ? 'Report generated and saved.' : 'Preview generated (not saved).');
    if (saved) loadReports();
  };

  const handleExport = async () => {
    if (!selected) return;
    setExporting(true);
    setActionError(null);
    try {
      const filename = await downloadReportJson(
        selected.data,
        selected.saved ? selected.data.id : undefined
      );
      setNotice(`Downloaded ${filename}`);
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to export report as JSON.'));
    } finally {
      setExporting(false);
    }
  };

  const handleExportItem = async (item) => {
    setActionError(null);
    try {
      const filename = await downloadReportJson(item, item.id);
      setNotice(`Downloaded ${filename}`);
    } catch (err) {
      setActionError(errorMessage(err, `Unable to export report #${item.id} as JSON.`));
    }
  };

  const handlePrint = () => {
    setActionError(null);
    try {
      printReportToPdf();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to open the browser print dialog.'));
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm(`Delete report #${id}? This cannot be undone.`)) return;
    setDeletingId(id);
    setActionError(null);
    setNotice(null);
    try {
      await deleteReport(id);
      if (selected?.saved && selected.data.id === id) setSelected(null);
      setNotice(`Report #${id} deleted.`);
      await loadReports();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to delete report.'));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-6">
      {notice && (
        <div className="no-print flex items-center justify-between gap-3 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-4 py-2.5 text-sm text-cyan-200">
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-xs text-cyan-300/80 hover:text-cyan-100"
          >
            Dismiss
          </button>
        </div>
      )}
      {actionError && (
        <div className="no-print flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      <div className="no-print flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="section-title">Saved Reports</h2>
          <p className="mt-1 text-sm text-slate-400">
            Authorized intelligence summaries built from existing fictional/simulated records only.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by report type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-200 outline-none focus:border-cyan-400/60"
          >
            <option value="">All types</option>
            {Object.entries(TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={loadReports}
            disabled={listLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-800/80 px-3 py-2 text-xs font-medium text-slate-300 transition-colors hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-50"
          >
            <RefreshCw size={14} className={listLoading ? 'animate-spin' : ''} /> Refresh
          </button>
          {isStaff && (
            <button
              type="button"
              onClick={() => {
                setShowForm((open) => !open);
                setActionError(null);
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/20 px-4 py-2 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/40 transition-colors hover:bg-cyan-500/30"
            >
              <FilePlus2 size={16} /> {showForm ? 'Hide Generator' : 'Generate Report'}
            </button>
          )}
        </div>
      </div>

      {showForm && isStaff && (
        <div className="no-print">
          <ReportGeneratorForm
            onGenerated={handleGenerated}
            onCancel={() => setShowForm(false)}
          />
        </div>
      )}

      {previewLoading && (
        <div className="no-print glass-card flex flex-col items-center justify-center gap-2 py-12 text-slate-400">
          <Loader2 size={22} className="animate-spin text-cyan-300" />
          <span className="text-sm">Loading report preview...</span>
        </div>
      )}
      {previewError && !previewLoading && (
        <div className="no-print glass-card flex flex-col items-center justify-center gap-3 py-10 text-center">
          <AlertTriangle size={24} className="text-rose-400" />
          <div>
            <p className="text-sm font-medium text-rose-300">Unable to load report</p>
            <p className="mt-1 text-xs text-slate-400">{previewError}</p>
          </div>
          <button
            type="button"
            onClick={() => setPreviewError(null)}
            className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-400/40"
          >
            Dismiss
          </button>
        </div>
      )}
      {selected && !previewLoading && (
        <ReportPreview
          report={selected.data}
          saved={selected.saved}
          onExport={handleExport}
          onPrint={handlePrint}
          onDelete={isStaff && selected.saved ? () => handleDelete(selected.data.id) : undefined}
          onClose={() => setSelected(null)}
          exporting={exporting}
          deleting={deletingId === selected.data.id}
        />
      )}

      <div className="no-print glass-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-700/50 px-5 py-4">
          <div className="flex items-center gap-2">
            <FileText size={18} className="text-cyan-300" />
            <h2 className="section-title">Report Library</h2>
            <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200 ring-1 ring-cyan-400/20">
              {listLoading ? '—' : items.length}
            </span>
          </div>
          <p className="text-xs text-slate-500">JSON export • browser Print-to-PDF</p>
        </div>

        {listLoading ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-400">
            <Loader2 size={22} className="animate-spin text-cyan-300" />
            <span className="text-sm">Loading saved reports...</span>
          </div>
        ) : listError ? (
          <div className="flex flex-col items-center justify-center gap-3 py-12 text-center">
            <AlertTriangle size={24} className="text-rose-400" />
            <div>
              <p className="text-sm font-medium text-rose-300">Unable to load saved reports</p>
              <p className="mt-1 text-xs text-slate-400">{listError}</p>
            </div>
            <button
              type="button"
              onClick={loadReports}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
            >
              <RefreshCw size={14} /> Retry
            </button>
          </div>
        ) : !items.length ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-center text-slate-400">
            <FileText size={26} className="text-slate-500" />
            <p className="text-sm font-medium text-slate-300">No saved reports yet</p>
            <p className="max-w-md text-xs text-slate-500">
              {isStaff
                ? 'Generate a report from existing fictional/simulated records.'
                : 'Staff accounts can generate and delete reports; you can view and export reports you created.'}
            </p>
            {isStaff && (
              <button
                type="button"
                onClick={() => setShowForm(true)}
                className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
              >
                <FilePlus2 size={14} /> Generate Report
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-700/60 text-slate-400">
                  <th className="px-3 py-3 font-medium">ID</th>
                  <th className="px-3 py-3 font-medium">Title</th>
                  <th className="px-3 py-3 font-medium">Type</th>
                  <th className="px-3 py-3 font-medium">Classification</th>
                  <th className="px-3 py-3 font-medium">Owner</th>
                  <th className="px-3 py-3 font-medium">Created</th>
                  <th className="px-3 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} className="border-b border-slate-800/80 hover:bg-navy-800/40">
                    <td className="px-3 py-3 font-mono text-xs text-cyan-300">#{item.id}</td>
                    <td className="max-w-xs truncate px-3 py-3 text-slate-100" title={item.title}>
                      {item.title}
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-300">
                      {TYPE_LABELS[item.report_type] || item.report_type}
                    </td>
                    <td className="px-3 py-3">
                      <span className="rounded-full bg-violet-500/10 px-2 py-0.5 text-[11px] text-violet-300 ring-1 ring-violet-400/20">
                        {item.data_classification}
                      </span>
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-400">
                      {item.created_by_username || '—'}
                    </td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-400">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => openReport(item.id)}
                          title="View report"
                          className="rounded-md border border-slate-700/70 bg-navy-900/70 p-1.5 text-cyan-300 hover:border-cyan-400/40"
                        >
                          <Eye size={14} />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleExportItem(item)}
                          title="Export JSON"
                          className="rounded-md border border-slate-700/70 bg-navy-900/70 p-1.5 text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
                        >
                          <Download size={14} />
                        </button>
                        {isStaff && (
                          <button
                            type="button"
                            onClick={() => handleDelete(item.id)}
                            disabled={deletingId === item.id}
                            title="Delete report"
                            className="rounded-md border border-slate-700/70 bg-navy-900/70 p-1.5 text-rose-300 hover:border-rose-400/40 disabled:opacity-50"
                          >
                            {deletingId === item.id ? (
                              <Loader2 size={14} className="animate-spin" />
                            ) : (
                              <Trash2 size={14} />
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
