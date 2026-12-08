/**
 * {
 *   module : fraud.types.ts
 *   desc   : Dinh nghia tap hop cac kieu du lieu TypeScript ho tro JWT Auth va RBAC
 * }
 */

export type UserRole = "ANALYST" | "MANAGER" | "ML_ENGINEER";

export interface UserProfile {
  readonly email: string;
  readonly role: UserRole;
  readonly name?: string;
}

export interface AuthTokenResponse {
  readonly access_token: string;
  readonly token_type: string;
  readonly role: UserRole;
  readonly email: string;
}

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";

export type CaseStatus = "OPEN" | "ASSIGNED" | "UNDER_REVIEW" | "ESCALATED" | "CLOSED";

export type AnalystDecision = "LEGITIMATE" | "CONFIRMED_FRAUD" | "NEED_MORE_INFO";

export interface ShapFeature {
  readonly featureName: string;
  readonly featureValue: number;
  readonly shapValue: number;
  readonly label?: string;
}

export interface FraudCase {
  readonly id: string;
  readonly transactionId?: string;
  readonly transaction_id?: string;
  readonly riskLevel?: RiskLevel;
  readonly risk_level?: RiskLevel;
  readonly riskScore?: number;
  readonly risk_score?: number;
  readonly status: CaseStatus;
  readonly assignedTo?: string | null;
  readonly assigned_to?: string | null;
  readonly createdAt?: string;
  readonly created_at?: string;
  readonly closedAt?: string | null;
  readonly closed_at?: string | null;
  readonly transaction?: {
    amount: number;
    currency: string;
    channel: string;
    createdAt?: string;
    created_at?: string;
    accountId?: string;
    account_id?: string;
    merchantId?: string;
    merchant_id?: string;
  };
  readonly shapValues?: ShapFeature[];
  readonly shap_values?: ShapFeature[];
  readonly history?: Array<{
    id: string;
    amount: number;
    currency: string;
    channel: string;
    status: string;
    createdAt?: string;
    created_at?: string;
  }>;
}

export interface PaginatedFraudCases {
  readonly items: FraudCase[];
  readonly next_cursor: string | null;
  readonly has_more: boolean;
  readonly total_count: number;
}

export interface ModelVersion {
  readonly id: string;
  readonly name: string;
  readonly version: string;
  readonly prAuc?: number;
  readonly pr_auc?: number;
  readonly recall: number;
  readonly precision: number;
  readonly f1Score?: number;
  readonly f1_score?: number;
  readonly brierScore?: number;
  readonly brier_score?: number;
  readonly expectedCost?: number;
  readonly expected_cost?: number;
  readonly status: "CANDIDATE" | "PRODUCTION" | "RETIRED";
  readonly isShadow?: boolean;
  readonly is_shadow?: boolean;
  readonly createdAt?: string;
  readonly created_at?: string;
}

export interface DashboardMetrics {
  readonly fraud_rate: number;
  readonly fp_rate: number;
  readonly cases_reviewed_today: number;
  readonly total_cases: number;
  readonly total_transactions: number;
  readonly risk_distribution: Array<{
    level: string;
    count: number;
    color: string;
  }>;
  readonly trend: Array<{
    date: string;
    fraud_rate: number;
    fp_rate: number;
    volume: number;
    reviewed?: number;
  }>;
}

export interface DriftMetrics {
  readonly overall_psi: number;
  readonly status: "HEALTHY" | "DRIFTED";
  readonly threshold: number;
  readonly sample_count: number;
}

export interface LatencyMetrics {
  readonly p50_ms: number;
  readonly p95_ms: number;
  readonly p99_ms: number;
  readonly avg_ms: number;
  readonly sample_count: number;
  readonly target_p95_ms: number;
  readonly status: "NORMAL" | "WARNING";
}

export interface ShadowComparison {
  readonly champion_version: string;
  readonly shadow_version: string | null;
  readonly compared_count: number;
  readonly agreement_rate: number;
  readonly avg_score_diff: number;
  readonly champion_high_count: number;
  readonly shadow_high_count: number;
}

export interface BusinessRule {
  readonly id: string;
  readonly name: string;
  readonly field: string;
  readonly operator: string;
  readonly threshold: number;
  readonly action: "FORCE_HIGH" | "ADD_SCORE";
  readonly score_delta: number;
  readonly enabled: boolean;
  readonly updated_by?: string | null;
  readonly created_at: string;
  readonly updated_at?: string;
}

export interface FeedbackSummary {
  readonly total_labels: number;
  readonly fraud_labels: number;
  readonly legitimate_labels: number;
  readonly min_required_per_class: number;
  readonly ready_for_retrain: boolean;
}

export interface RetrainResult {
  readonly version: string;
  readonly status: string;
  readonly is_shadow: boolean;
  readonly labels_used: number;
  readonly pr_auc: number;
  readonly brier_score: number;
  readonly expected_cost: number;
}

/** Một nút trong đồ thị thực thể (Tài khoản, Thiết bị, Merchant hoặc Tài khoản liên kết). */
export interface EntityGraphNode {
  readonly id: string;
  readonly type: "ACCOUNT" | "DEVICE" | "MERCHANT" | "PEER_ACCOUNT";
  readonly label: string;
  readonly full_id: string;
  readonly is_focal: boolean;
  readonly risk_flag: boolean;
  readonly txn_count?: number;
  readonly total_amount?: number;
}

/** Một cạnh liên kết giữa hai thực thể trong đồ thị gian lận. */
export interface EntityGraphEdge {
  readonly source: string;
  readonly target: string;
  readonly relation: "USED_DEVICE" | "TRANSACTED_AT" | "SHARED_DEVICE" | "SHARED_MERCHANT";
  readonly count: number;
}

/** Đồ thị mạng lưới thực thể cho một vụ việc gian lận (Causal Entity-Graph v3.0). */
export interface CaseEntityGraph {
  readonly case_id: string;
  readonly focal_account_id: string | null;
  readonly device_id: string | null;
  readonly merchant_id: string | null;
  readonly nodes: EntityGraphNode[];
  readonly edges: EntityGraphEdge[];
  readonly summary: {
    readonly shared_device_accounts_24h: number;
    readonly device_txn_count_1h: number;
    readonly merchant_unique_accounts_1h: number;
    readonly connected_peer_accounts: number;
    readonly ring_risk_flag: boolean;
  };
}
