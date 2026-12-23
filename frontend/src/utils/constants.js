// Sample fictional data for UI scaffolding only.
// Do NOT treat these as real-world identities or live intelligence.

export const stats = [
  { title: 'Tracked Actors', value: '24', change: '+3 this month (sample)', tone: 'cyan' },
  { title: 'Indicators Collected', value: '1,284', change: '+12% vs last week (sample)', tone: 'blue' },
  { title: 'Active Campaigns', value: '7', change: '2 under review (sample)', tone: 'amber' },
  { title: 'High-Risk Alerts', value: '5', change: 'Requires analyst review (sample)', tone: 'rose' },
];

export const threatTrend = [
  { month: 'Jan', indicators: 120, alerts: 12 },
  { month: 'Feb', indicators: 160, alerts: 18 },
  { month: 'Mar', indicators: 150, alerts: 14 },
  { month: 'Apr', indicators: 210, alerts: 22 },
  { month: 'May', indicators: 260, alerts: 19 },
  { month: 'Jun', indicators: 310, alerts: 28 },
];

export const threatActors = [
  { id: 'A-001', alias: 'Crimson Fox', type: 'Ransomware', risk: 'High', status: 'Active', lastSeen: '2026-03-12' },
  { id: 'A-002', alias: 'Night Viper', type: 'Data Broker (Simulated)', risk: 'Medium', status: 'Monitoring', lastSeen: '2026-03-10' },
  { id: 'A-003', alias: 'Iron Specter', type: 'Phishing', risk: 'High', status: 'Active', lastSeen: '2026-03-14' },
  { id: 'A-004', alias: 'Silent Ledger', type: 'Fraud (Simulated)', risk: 'Low', status: 'Dormant', lastSeen: '2026-02-27' },
  { id: 'A-005', alias: 'Azure Mantis', type: 'Malware', risk: 'Critical', status: 'Active', lastSeen: '2026-03-15' },
];

export const intelligenceRecords = [
  { id: 'INT-1042', indicator: 'malicious-example[.]com', type: 'Domain', source: 'Public Feed (Sample)', confidence: 'High', reported: '2026-03-15' },
  { id: 'INT-1041', indicator: '198.51.100.23', type: 'IP Address', source: 'OSINT Dataset (Sample)', confidence: 'Medium', reported: '2026-03-14' },
  { id: 'INT-1040', indicator: 'e3b0c44298fc1c14... (hash)', type: 'File Hash', source: 'Malware Repo (Sample)', confidence: 'High', reported: '2026-03-14' },
  { id: 'INT-1039', indicator: 'phish-kit-sample.zip', type: 'Artifact', source: 'Simulated Dataset', confidence: 'Low', reported: '2026-03-13' },
  { id: 'INT-1038', indicator: 'actor-contact@example.invalid', type: 'Email (Fictional)', source: 'Simulated Dataset', confidence: 'Medium', reported: '2026-03-12' },
];

export const reports = [
  { id: 'RPT-021', name: 'Weekly Threat Summary', date: '2026-03-15', status: 'Draft', owner: 'Analyst A' },
  { id: 'RPT-020', name: 'Actor Profile: Azure Mantis', date: '2026-03-13', status: 'Ready', owner: 'Analyst B' },
  { id: 'RPT-019', name: 'Indicator Trend Review', date: '2026-03-10', status: 'Ready', owner: 'Analyst A' },
];
