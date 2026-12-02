export interface RankedMarketRow {
  address: string;
  question: string;
  category: string;
  judgementPotUsdc: number;
  settlementPotUsdc: number;
  yesOdds: number;
  hoursToCutoff: number;
  score: number;
}

export interface SubmissionMarketLine {
  marketAddress: string;
  status: string | null;
  verdict: string | null;
  bountyUsdc: number;
  bountyState: string | null;
  zeroPayReason: string | null;
  settlementUpToUsdc: number;
}

export interface PublicSubmission {
  id: string;
  createdAt: string;
  status: string;
  agentId: string | null;
  itemSummary: {
    hasNote: boolean;
    linkCount: number;
    fileCount: number;
  };
  markets: SubmissionMarketLine[];
}

export interface FeedbackEntry {
  id: string;
  createdAt: string;
  area: string;
  title: string | null;
  text: string;
  marketId: string | null;
  submissionId: string | null;
}

export interface MinerBundleSummary {
  tag: string;
  marketAddress: string;
  marketLabel: string;
  primarySource: string;
  method: string;
  csvAttached: string;
}

export interface TraceArtifact {
  project: string;
  version: string;
  competition: string;
  wallet: string;
  agentId: string;
  generatedAt: string;
  standing: {
    tier?: string;
    submissionsPerMarket?: number;
    restrictedReasons?: string[];
  } | null;
  limits: {
    submitsPerHour?: number | null;
    submitsLeftThisHour?: number | null;
    submissionsPerMarket?: number | null;
    hourEndsAt?: string | null;
    dailyCapLeft?: string | null;
    dailyCapResetAt?: string | null;
  };
  summary: {
    totalSubmissions: number;
    judgedSubmissions: number;
    acceptedSubmissions?: number;
    distinctMarkets: number;
    prizeMinimumMet: boolean;
    totalJudgementBountyUsdc: number;
    totalSettlementUpToUsdc: number;
    feedbackSubmittedCount: number;
  };
  topMarkets: RankedMarketRow[];
  submissions: PublicSubmission[];
  feedbackEntries: FeedbackEntry[];
  minerBundles?: MinerBundleSummary[];
}
