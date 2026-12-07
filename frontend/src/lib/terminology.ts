/**
 * Single Source of Truth cho từ vựng giao diện, nhãn trạng thái, tên yếu tố SHAP và tooltip giải thích.
 */

/** Nhãn tiếng Việt thống nhất cho 16 yếu tố ảnh hưởng (khớp backend FEATURE_LABELS). */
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
};

/** Bộ 6 nội dung tooltip giải thích thuật ngữ dùng chung cho cả chuyên viên và data scientist. */
export const TERM_TOOLTIPS = {
  riskScore: "Điểm từ 0 đến 100 do mô hình tính. Càng cao thì khả năng gian lận càng lớn.",
  shap: "Mức đóng góp của từng yếu tố vào điểm rủi ro của giao dịch này. Thanh đỏ làm tăng rủi ro, thanh xanh làm giảm rủi ro.",
  treeExplainer: "Phương pháp giải thích kết quả của các mô hình dạng cây quyết định.",
  logScale: "Cách biểu diễn số tiền giúp mô hình so sánh công bằng giữa khoản nhỏ và khoản rất lớn.",
  escalate: "Gửi vụ việc lên cấp cao hơn khi chưa đủ căn cứ để kết luận.",
  auditTrail: "Lý do của bạn được lưu lại cùng thời gian và người thực hiện, phục vụ kiểm tra sau này.",
  psi: "Mức thay đổi của dữ liệu hiện tại so với dữ liệu lúc huấn luyện. Càng thấp càng ổn định.",
  championShadow: "Champion là mô hình đang vận hành chính; Shadow là mô hình mới chạy thử song song để so sánh mà chưa ảnh hưởng đến kết quả thật.",
  expectedCost: "Tổng chi phí sai lầm ước tính trên tập kiểm thử, với mỗi vụ gian lận bỏ sót chịu phạt gấp 100 lần một cảnh báo sai. Càng thấp càng tốt.",
  fpr: "Tỷ lệ giao dịch hợp lệ bị cảnh báo nhầm là gian lận (Số cảnh báo sai / Tổng số giao dịch hợp lệ đã kiểm tra).",
} as const;

const CASE_STATUS_LABELS: Record<string, string> = {
  OPEN: "Đang mở",
  ASSIGNED: "Đã phân công",
  UNDER_REVIEW: "Đang thẩm định",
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
  REVIEWED: "Đã thẩm định",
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

/** Chuyển mã trạng thái phiên bản mô hình sang tiếng Việt thống nhất. */
export function formatModelStatus(status?: string): string {
  return (status && MODEL_STATUS_LABELS[status]) || status || "Ứng viên";
}

/** Chuyển mã trạng thái giao dịch sang tiếng Việt thống nhất. */
export function formatTxnStatus(status?: string): string {
  return (status && TXN_STATUS_LABELS[status]) || status || "Đã chấm điểm";
}

/** Trả về nhãn nghiệp vụ thống nhất cho tên đặc trưng kỹ thuật. */
export function formatFeatureLabel(featureName: string, fallback?: string): string {
  return FEATURE_DISPLAY_LABELS[featureName] || fallback || featureName;
}

/** Định dạng số thập phân theo chuẩn dấu phẩy tiếng Việt. */
export function formatViNumber(value: number, maxDigits = 2, minDigits = 0): string {
  return value.toLocaleString("vi-VN", {
    minimumFractionDigits: minDigits,
    maximumFractionDigits: maxDigits,
  });
}
