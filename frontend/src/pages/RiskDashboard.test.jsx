import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';

const mocks = vi.hoisted(() => ({
  getRiskSummary: vi.fn(),
  listRiskScores: vi.fn(),
  calculateRiskScore: vi.fn(),
  listActors: vi.fn(),
  listIndicators: vi.fn(),
}));

vi.mock('../services/api', () => mocks);

import RiskDashboard from './RiskDashboard';

const assessment = {
  id: 42,
  entity_type: 'actor',
  entity_id: 3,
  entity_label: 'Cobalt Lantern (Fictional)',
  overall_score: 62,
  risk_category: 'high',
  factors: [
    { key: 'confidence', label: 'Record Confidence', score: 20, max_score: 30, explanation: 'Medium confidence contributes 20/30 points.', source: 'ThreatActor.confidence_level' },
    { key: 'evidence', label: 'Evidence Availability & Quality', score: 18, max_score: 25, explanation: 'Two linked evidence references contribute 18/25 points.', source: 'Evidence' },
    { key: 'relationships', label: 'Relationship Confidence & Links', score: 14, max_score: 20, explanation: 'Two relationships contribute 14/20 points.', source: 'Relationship' },
    { key: 'recency', label: 'Activity Recency', score: 7, max_score: 15, explanation: 'Most recent activity 120 days ago contributes 7/15 points.', source: 'Activity.event_date' },
    { key: 'completeness', label: 'Data Completeness', score: 3, max_score: 10, explanation: '1 of 3 fields present contributes 3/10 points.', source: 'Source record metadata' },
  ],
  evidence_references: [
    { id: 7, title: 'Fictional Risk Briefing', source_name: 'Simulated Dataset', data_classification: 'simulated' },
  ],
  missing_data_warnings: ['No dated activity or last_seen information available.'],
  formula_version: '1.0',
  factor_max_total: 100,
  result_label: 'Analytical estimate (not a confirmed threat)',
  disclaimer: 'Analytical prioritization aid, not a confirmed threat.',
  is_latest: true,
  calculated_by_username: 'analyst',
  calculated_at: '2026-12-25T10:00:00Z',
};

const summary = {
  total_records: 1,
  low: 0,
  moderate: 0,
  high: 1,
  critical: 0,
  latest_assessment_at: '2026-12-25T10:00:00Z',
  disclaimer: 'Analytical estimate only.',
};

describe('RiskDashboard', () => {
  beforeEach(() => {
    mocks.getRiskSummary.mockResolvedValue({ data: summary });
    mocks.listRiskScores.mockResolvedValue({
      data: { count: 1, next: null, previous: null, results: [assessment] },
    });
    mocks.listActors.mockResolvedValue({
      data: { results: [{ id: 3, name: 'Cobalt Lantern (Fictional)' }] },
    });
    mocks.listIndicators.mockResolvedValue({ data: { results: [] } });
    mocks.calculateRiskScore.mockResolvedValue({ data: { ...assessment, id: 43 } });
  });

  it('renders category statistics and explainable breakdown for a selected assessment', async () => {
    render(<RiskDashboard />);

    expect(await screen.findByText('Cobalt Lantern (Fictional)')).toBeInTheDocument();
    expect(screen.getByText('Total Assessed Records')).toBeInTheDocument();
    expect(screen.getByText('Low Risk')).toBeInTheDocument();
    expect(screen.getByText('Moderate Risk')).toBeInTheDocument();
    expect(screen.getByText('High Risk')).toBeInTheDocument();
    expect(screen.getByText('Critical Risk')).toBeInTheDocument();
    expect(screen.getByText('62/100')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Cobalt Lantern (Fictional)'));

    expect(await screen.findByText('Score Breakdown & Explainability')).toBeInTheDocument();
    expect(screen.getByText('Factor maximums sum to 100 points · Formula v1.0 · Total 62/100')).toBeInTheDocument();
    expect(screen.getAllByText('20/30').length).toBeGreaterThan(0);
    expect(screen.getAllByText('18/25').length).toBeGreaterThan(0);
    expect(screen.getAllByText('14/20').length).toBeGreaterThan(0);
    expect(screen.getAllByText('7/15').length).toBeGreaterThan(0);
    expect(screen.getAllByText('3/10').length).toBeGreaterThan(0);
    expect(screen.getByText('Fictional Risk Briefing')).toBeInTheDocument();
    expect(screen.getByText('No dated activity or last_seen information available.')).toBeInTheDocument();
    expect(screen.getAllByText('Analytical prioritization aid, not a confirmed threat.').length).toBeGreaterThan(0);
    expect(await screen.findByText('Calculation History')).toBeInTheDocument();
  });

  it('filters assessments by risk category and search', async () => {
    render(<RiskDashboard />);
    await screen.findByText('Cobalt Lantern (Fictional)');

    fireEvent.change(screen.getByLabelText('Filter by risk category'), { target: { value: 'high' } });
    await waitFor(() => {
      expect(mocks.listRiskScores).toHaveBeenCalledWith(
        expect.objectContaining({ category: 'high', page: 1 })
      );
    });

    fireEvent.change(screen.getByLabelText('Search risk assessments'), {
      target: { value: 'Cobalt' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));
    await waitFor(() => {
      expect(mocks.listRiskScores).toHaveBeenCalledWith(
        expect.objectContaining({ search: 'Cobalt', category: 'high' })
      );
    });
  });

  it('calculates risk from existing records through the modal', async () => {
    render(<RiskDashboard />);
    await screen.findByText('Cobalt Lantern (Fictional)');

    fireEvent.click(screen.getByRole('button', { name: /calculate risk/i }));
    expect(await screen.findByRole('heading', { name: 'Calculate Risk Score' })).toBeInTheDocument();

    const recordSelect = await screen.findByLabelText('Existing record');
    fireEvent.change(recordSelect, { target: { value: '3' } });
    fireEvent.click(screen.getByRole('button', { name: /calculate risk score/i }));

    await waitFor(() => {
      expect(mocks.calculateRiskScore).toHaveBeenCalledWith({
        entity_type: 'actor',
        entity_id: 3,
      });
    });
    expect(await screen.findByText(/Calculated analytical estimate for Cobalt Lantern/i)).toBeInTheDocument();
  });
});
