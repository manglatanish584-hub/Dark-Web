import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Cases from './Cases';
import CaseDetails from './CaseDetails';
import { useAuth } from '../context/AuthContext';
import {
  addCaseNote,
  createCase,
  deleteCase,
  getCase,
  getCaseActivity,
  getCaseEvidence,
  getCaseNotes,
  getCaseSummary,
  linkCaseEvidence,
  listCaseAssignees,
  listCases,
  listEvidence,
  unlinkCaseEvidence,
  updateCase,
} from '../services/api';

vi.mock('../context/AuthContext', () => ({ useAuth: vi.fn() }));
vi.mock('../services/api', () => ({
  addCaseNote: vi.fn(),
  createCase: vi.fn(),
  deleteCase: vi.fn(),
  getCase: vi.fn(),
  getCaseActivity: vi.fn(),
  getCaseEvidence: vi.fn(),
  getCaseNotes: vi.fn(),
  getCaseSummary: vi.fn(),
  linkCaseEvidence: vi.fn(),
  listCaseAssignees: vi.fn(),
  listCases: vi.fn(),
  listEvidence: vi.fn(),
  unlinkCaseEvidence: vi.fn(),
  updateCase: vi.fn(),
}));

const SUMMARY = {
  total_cases: 3,
  open_cases: 1,
  in_progress_cases: 1,
  critical_cases: 1,
  recently_updated: [
    {
      id: 1,
      case_id: 'CASE-2026-0001',
      title: 'Fictional Beacon',
      priority: 'critical',
      status: 'open',
      updated_at: '2026-12-25T10:00:00Z',
    },
  ],
};

const MOCK_CASE = {
  id: 1,
  case_id: 'CASE-2026-0001',
  title: 'Fictional Beacon',
  description: 'Simulated investigation of fictional beacon traffic.',
  priority: 'critical',
  status: 'open',
  created_by: 2,
  created_by_username: 'staff_user',
  assigned_to: 3,
  assigned_to_username: 'analyst_user',
  created_at: '2026-12-24T09:00:00Z',
  updated_at: '2026-12-25T10:00:00Z',
  due_date: '2026-12-31',
  evidence_count: 1,
  note_count: 1,
  activity_count: 3,
  linked_actors: [{ id: 7, name: 'Violet Quill (Fictional)', confidence_level: 'low' }],
  linked_indicators: [{ id: 9, indicator_type: 'domain', value: 'violet-quill.example' }],
  linked_evidence: [
    {
      id: 10,
      case: 1,
      evidence: 5,
      added_by_username: 'analyst_user',
      added_at: '2026-12-25T09:30:00Z',
      notes: 'Fictional reference',
      evidence_detail: {
        id: 5,
        title: 'Fictional Campaign Briefing',
        source_name: 'Simulated Dataset',
        data_classification: 'simulated',
      },
    },
  ],
  notes: [
    {
      id: 4,
      author_username: 'analyst_user',
      note: 'Initial triage note',
      created_at: '2026-12-25T09:45:00Z',
    },
  ],
  activity: [
    {
      id: 1,
      action: 'created',
      description: 'Created case CASE-2026-0001.',
      performed_by_username: 'staff_user',
      timestamp: '2026-12-25T09:00:00Z',
    },
  ],
};

function setAuth({ isStaff = true, userId = 2 } = {}) {
  useAuth.mockReturnValue({
    isAuthenticated: true,
    isStaff,
    user: { id: userId, username: isStaff ? 'staff_user' : 'analyst_user' },
  });
}

function renderCases() {
  return render(
    <MemoryRouter initialEntries={['/cases']}>
      <Cases />
    </MemoryRouter>
  );
}

function renderCaseDetails(id = '1') {
  return render(
    <MemoryRouter initialEntries={[`/cases/${id}`]}>
      <Routes>
        <Route path="/cases/:id" element={<CaseDetails />} />
      </Routes>
    </MemoryRouter>
  );
}

describe('Cases dashboard', () => {
  beforeEach(() => {
    setAuth();
    getCaseSummary.mockResolvedValue({ data: SUMMARY });
    listCases.mockResolvedValue({ data: { count: 1, results: [SUMMARY.recently_updated[0]], next: null, previous: null } });
    listCaseAssignees.mockResolvedValue({ data: { results: [{ id: 2, username: 'staff_user', is_staff: true }] } });
  });

  it('shows dashboard stats and recently updated cases', async () => {
    renderCases();
    expect(screen.getByText('Loading investigation cases...')).toBeInTheDocument();
    expect((await screen.findAllByText('CASE-2026-0001')).length).toBeGreaterThan(0);
    expect(screen.getByText('Total Cases')).toBeInTheDocument();
    expect(screen.getByText('Critical Priority')).toBeInTheDocument();
    expect((await screen.findAllByText('Fictional Beacon')).length).toBeGreaterThan(0);
  });

  it('shows empty and error states', async () => {
    listCases.mockResolvedValueOnce({ data: { count: 0, results: [], next: null, previous: null } });
    const { unmount } = renderCases();
    expect(await screen.findByText('No cases found')).toBeInTheDocument();
    unmount();

    listCases.mockRejectedValueOnce(new Error('Network error'));
    renderCases();
    expect(await screen.findByText('Unable to load cases')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry/i })).toBeInTheDocument();
  });

  it('applies search, status and priority filters', async () => {
    renderCases();
    await screen.findAllByText('Fictional Beacon');

    fireEvent.change(screen.getByLabelText('Search cases'), { target: { value: 'Beacon' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    await waitFor(() =>
      expect(listCases).toHaveBeenCalledWith(expect.objectContaining({ search: 'Beacon', page: 1 }))
    );

    fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'in_progress' } });
    await waitFor(() =>
      expect(listCases).toHaveBeenCalledWith(expect.objectContaining({ status: 'in_progress' }))
    );

    fireEvent.change(screen.getByLabelText('Filter by priority'), { target: { value: 'critical' } });
    await waitFor(() =>
      expect(listCases).toHaveBeenCalledWith(expect.objectContaining({ priority: 'critical' }))
    );
  });

  it('creates a case through the form', async () => {
    createCase.mockResolvedValue({ data: { id: 2, case_id: 'CASE-2026-0002' } });
    renderCases();
    await screen.findAllByText('Fictional Beacon');

    fireEvent.click(screen.getByRole('button', { name: /Create Case/i }));
    fireEvent.change(screen.getByLabelText(/Title/i), { target: { value: 'Fictional New Case' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create Case' }));

    await waitFor(() =>
      expect(createCase).toHaveBeenCalledWith(
        expect.objectContaining({ title: 'Fictional New Case', status: 'open', priority: 'medium' })
      )
    );
    expect(await screen.findByText('Case CASE-2026-0002 created.')).toBeInTheDocument();
  });

  it('confirms before deleting and hides delete from non-creators', async () => {
    window.confirm = vi.fn(() => false);
    deleteCase.mockResolvedValue({ status: 204 });
    renderCases();
    await screen.findAllByText('Fictional Beacon');

    fireEvent.click(screen.getByTitle('Delete case'));
    expect(window.confirm).toHaveBeenCalledTimes(1);
    expect(deleteCase).not.toHaveBeenCalled();

    window.confirm.mockReturnValue(true);
    fireEvent.click(screen.getByTitle('Delete case'));
    await waitFor(() => expect(deleteCase).toHaveBeenCalledWith(1));
    expect(await screen.findByText('Case CASE-2026-0001 deleted.')).toBeInTheDocument();
  });

  it('hides edit/delete actions for unauthorized analysts', async () => {
    setAuth({ isStaff: false, userId: 99 });
    renderCases();
    await screen.findAllByText('Fictional Beacon');
    expect(screen.queryByTitle('Delete case')).not.toBeInTheDocument();
    expect(screen.queryByTitle('Edit case')).not.toBeInTheDocument();
  });
});

describe('CaseDetails', () => {
  beforeEach(() => {
    setAuth();
    getCase.mockResolvedValue({ data: MOCK_CASE });
    getCaseEvidence.mockResolvedValue({ data: { results: MOCK_CASE.linked_evidence, count: 1 } });
    getCaseNotes.mockResolvedValue({ data: { results: MOCK_CASE.notes, count: 1 } });
    getCaseActivity.mockResolvedValue({ data: { results: MOCK_CASE.activity, count: 1 } });
    listEvidence.mockResolvedValue({
      data: {
        results: [
          ...MOCK_CASE.linked_evidence.map((item) => item.evidence_detail),
          { id: 6, title: 'Unlinked Fictional Note', source_name: 'Simulated Dataset' },
        ],
      },
    });
    listCaseAssignees.mockResolvedValue({ data: { results: [{ id: 2, username: 'staff_user', is_staff: true }] } });
    updateCase.mockResolvedValue({ data: MOCK_CASE });
  });

  it('renders case metadata, derived links, evidence, notes and activity', async () => {
    renderCaseDetails();
    expect(await screen.findByText('Fictional Beacon')).toBeInTheDocument();
    expect(screen.getByText('Violet Quill (Fictional)')).toBeInTheDocument();
    expect(screen.getByText('violet-quill.example')).toBeInTheDocument();
    expect(await screen.findByText('Fictional Campaign Briefing')).toBeInTheDocument();
    expect(screen.getByText('Initial triage note')).toBeInTheDocument();
    expect(screen.getByText(/Created case CASE-2026-0001/i)).toBeInTheDocument();
    expect(screen.getAllByText('analyst_user').length).toBeGreaterThan(0);
  });

  it('shows an error state when the case cannot be loaded', async () => {
    getCase.mockRejectedValueOnce(new Error('Forbidden'));
    renderCaseDetails();
    expect(await screen.findByText('Unable to open case')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry/i })).toBeInTheDocument();
  });

  it('adds an analyst note', async () => {
    addCaseNote.mockResolvedValue({ data: { id: 5, note: 'Follow-up note' } });
    renderCaseDetails();
    await screen.findByText('Initial triage note');

    fireEvent.change(screen.getByLabelText('Add a note'), { target: { value: 'Follow-up note' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add Note' }));
    await waitFor(() =>
      expect(addCaseNote).toHaveBeenCalledWith('1', { note: 'Follow-up note' })
    );
  });

  it('links existing evidence without duplicating records', async () => {
    linkCaseEvidence.mockResolvedValue({ data: { id: 11, evidence: 6 } });
    renderCaseDetails();
    await screen.findByText('Fictional Campaign Briefing');

    fireEvent.change(screen.getByLabelText(/Link existing evidence record/i), {
      target: { value: '6' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Link Evidence/i }));
    await waitFor(() =>
      expect(linkCaseEvidence).toHaveBeenCalledWith('1', {
        evidence: 6,
        notes: '',
      })
    );
  });

  it('unlinks evidence only after confirmation', async () => {
    window.confirm = vi.fn(() => false);
    unlinkCaseEvidence.mockResolvedValue({ status: 204 });
    renderCaseDetails();
    await screen.findByText('Fictional Campaign Briefing');

    fireEvent.click(screen.getByRole('button', { name: 'Unlink' }));
    expect(window.confirm).toHaveBeenCalledTimes(1);
    expect(unlinkCaseEvidence).not.toHaveBeenCalled();

    window.confirm.mockReturnValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Unlink' }));
    await waitFor(() => expect(unlinkCaseEvidence).toHaveBeenCalledWith('1', 5));
  });

  it('saves a quick status change', async () => {
    renderCaseDetails();
    await screen.findAllByText('Fictional Beacon');
    fireEvent.change(screen.getByLabelText('Quick status update'), {
      target: { value: 'in_progress' },
    });
    await waitFor(() =>
      expect(updateCase).toHaveBeenCalledWith('1', { status: 'in_progress' })
    );
  });
});
