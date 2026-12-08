/**
 * Single Source of Truth cho từ vựng giao diện, nhãn trạng thái, tên 20 yếu tố SHAP và bộ định dạng số chuẩn vi-VN.
 */

/** Nhãn tiếng Việt thống nhất cho 20 yếu tố ảnh hưởng (16 bảng + 4 Causal Entity-Graph, khớp backend FEATURE_LABELS). */
export const FEATURE_DISPLAY_LABELS: Record<string, string> = {
  txn_count_5m: "Số giao dịch trong 5 phút qua",
  txn_count_1h: "Số giao dịch trong 1 giờ qua",
  txn_count_24h: "Số giao dịch trong 24 giờ qua",
  amount_sum_1h: "Tổng tiền giao dịch trong 1 giờ qua",
  unique_merchants_1h: "Số merchant khác nhau trong 1 giờ qua",
  time_since_last_txn: "Thời gian từ giao dịch gần nhất (giây)",
  avg_amount_30d: "Số tiền trung bình 30 ngày của tài khoản",
  amount_ratio: "Số tiền so với trung bình 30 ngày",
  amount_log: "Quy mô số tiền (thang log)",
  amount_cents: "Phần lẻ của số tiền",
  is_round_amount: "Giao dịch số tiền chẵn nguyên",
  hour_of_day: "Giờ giao dịch trong ngày (0-23h)",
  day_of_week: "Ngày giao dịch trong tuần (0-6)",
  new_device_flag: "Thiết bị lần đầu giao dịch với tài khoản này",
  new_merchant_flag: "Merchant lần đầu giao dịch với tài khoản này",
  has_device_info: "Giao dịch có thông tin định danh thiết bị",
  device_shared_accounts_24h: "Số tài khoản khác dùng chung thiết bị (24h)",
  device_txn_count_1h: "Tổng giao dịch qua cùng thiết bị (1h)",
  merchant_unique_accounts_1h: "Số tài khoản giao dịch tại cùng merchant (1h)",
  merchant_amount_sum_1h_log: "Tổng tiền đổ vào cùng merchant trong 1h (log)",
};

/** Bộ nội dung tooltip giải thích thuật ngữ dùng chung cho cả chuyên viên rà soát và kỹ sư dữ liệu. */
export const TERM_TOOLTIPS = {
  riskScore: "Điểm từ 0 đến 100 do mô hình tính. Càng cao thì khả năng gian lận càng lớn.",
  shap: "Mức đóng góp của từng yếu tố vào điểm rủi ro của giao dịch này. Thanh hồng làm tăng rủi ro, thanh xanh làm giảm rủi ro.",
  treeExplainer: "Phương pháp SHAP TreeExplainer giải thích đóng góp từng đặc trưng của mô hình cây quyết định.",
  logScale: "Cách biểu diễn số tiền giúp mô hình so sánh công bằng giữa khoản nhỏ và khoản rất lớn.",
  escalate: "Chuyển vụ việc lên cấp xử lý cao hơn khi chưa đủ căn cứ để kết luận.",
  auditTrail: "Lý do của bạn được lưu cùng thời gian và người thực hiện, phục vụ kiểm toán sau này.",
  psi: "Chỉ số dịch chuyển phân bố dữ liệu (PSI) giữa tập hiện tại và tập tham chiếu. Cần tối thiểu 1.000 mẫu để đáng tin cậy; dưới 0,20 là ổn định.",
  championShadow: "Champion là mô hình đang vận hành chính; Shadow là mô hình mới chạy thử song song để so sánh mà chưa ảnh hưởng quyết định thật.",
  expectedCost: "Tổng chi phí sai lầm ước tính trên tập kiểm thử IEEE-CIS tại ngưỡng tối ưu chi phí τ = 0,01 (mỗi gian lận bỏ sót phạt gấp 100 lần cảnh báo sai).",
  fpr: "Tỷ lệ cảnh báo sai chuẩn FPR = FP / (FP + TN): số giao dịch hợp lệ bị cảnh báo nhầm chia cho tổng giao dịch không gian lận.",
} as const;

const CASE_STATUS_LABELS: Record<string, string> = {
  OPEN: "Đang mở",
  ASSIGNED: "Đã phân công",
  UNDER_REVIEW: "Đang rà soát",
  ESCALATED: "Đã chuyển cấp",
  CLOSED: "Đã đóng",
  ALL: "Tất cả",
};

const RISK_LEVEL_LABELS: Record<string, string> = {
  HIGH: "Rủi ro cao",
  MEDIUM: "Rủi ro trung bình",
  LOW: "Rủi ro thấp",
};

const RISK_FILTER_LABELS: Record<string, string> = {
  ALL: "Tất cả",
  HIGH: "Cao",
  MEDIUM: "Trung bình",
  LOW: "Thấp",
};

const MODEL_STATUS_LABELS: Record<string, string> = {
  PRODUCTION: "Đang vận hành",
  CANDIDATE: "Ứng viên",
  RETIRED: "Đã lưu trữ",
};

const TXN_STATUS_LABELS: Record<string, string> = {
  SCORED: "Đã chấm điểm",
  PENDING: "Đang xử lý",
  REVIEWED: "Đã rà soát",
  BLOCKED: "Đã chặn",
};

/** Chuyển mã trạng thái vụ việc sang tiếng Việt thống nhất. */
export function formatCaseStatus(status?: string): string {
  return (status && CASE_STATUS_LABELS[status]) || status || "Đang mở";
}

/** Chuyển mã mức rủi ro sang nhãn đầy đủ (Rủi ro cao / trung bình / thấp). */
export function formatRiskLevel(level?: string): string {
  return (level && RISK_LEVEL_LABELS[level]) || level || "Rủi ro thấp";
}

/** Chuyển mã mức rủi ro sang nhãn ngắn cho bộ lọc. */
export function formatRiskFilter(level: string): string {
  return RISK_FILTER_LABELS[level] || level;
}

/** Chuyển mã trạng thái phiên bản mô hình (kèm ngữ cảnh Shadow nếu đang chạy thử) sang tiếng Việt rõ nghĩa. */
export function formatModelStatus(status?: string, isShadow = false): string {
  if (status === "PRODUCTION") return MODEL_STATUS_LABELS.PRODUCTION;
  if (status === "CANDIDATE") return isShadow ? "Ứng viên · Đang chạy thử" : MODEL_STATUS_LABELS.CANDIDATE;
  if (status === "RETIRED") return isShadow ? "Lưu trữ · Đang chạy thử" : MODEL_STATUS_LABELS.RETIRED;
  return status || "Ứng viên";
}

/** Chuyển mã trạng thái giao dịch sang tiếng Việt thống nhất. */
export function formatTxnStatus(status?: string): string {
  return (status && TXN_STATUS_LABELS[status]) || status || "Đã chấm điểm";
}

/** Trả về nhãn nghiệp vụ thống nhất cho tên đặc trưng kỹ thuật. */
export function formatFeatureLabel(featureName: string, fallback?: string): string {
  return FEATURE_DISPLAY_LABELS[featureName] || fallback || featureName;
}

/** Định dạng số thập phân theo chuẩn dấu phẩy tiếng Việt (dấu chấm hàng nghìn, dấu phẩy thập phân). */
export function formatViNumber(value: number, maxDigits = 2, minDigits = 0): string {
  return Number(value || 0).toLocaleString("vi-VN", {
    minimumFractionDigits: minDigits,
    maximumFractionDigits: maxDigits,
  });
}

/** Định dạng tiền VND làm tròn không số lẻ theo chuẩn Việt Nam (ví dụ: 1.645.630 ₫). */
export function formatVnd(amount: number, currency = "VND"): string {
  const rounded = Math.round(Number(amount || 0));
  if (currency.toUpperCase() === "VND") {
    return `${rounded.toLocaleString("vi-VN")} ₫`;
  }
  return `${rounded.toLocaleString("vi-VN")} ${currency}`;
}

/** Định dạng chi phí USD theo chuẩn phân tách hàng nghìn vi-VN (ví dụ: 104.298 USD). */
export function formatUsd(amount: number): string {
  return `${Math.round(Number(amount || 0)).toLocaleString("vi-VN")} USD`;
}

/** Định dạng mốc thời gian đầy đủ gồm ngày/tháng và giờ:phút (ví dụ: 08/12 · 14:25). */
export function formatDateTimeShort(iso?: string): string {
  if (!iso) return "Vừa xong";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "Vừa xong";
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  return `${dd}/${mm} · ${hh}:${mi}`;
}
