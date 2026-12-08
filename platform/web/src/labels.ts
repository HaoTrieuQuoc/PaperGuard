import type { Rejected } from './types'

export const LABEL_COLORS: Record<string, string> = {
  abstract_block: '#7c3aed', author_block: '#db2777', body_text: '#64748b', caption: '#059669',
  equation: '#d97706', figure: '#2563eb', ignore: '#a3a3a3', keywords_block: '#0891b2',
  references_block: '#9333ea', section_heading: '#dc2626', table: '#ea580c', title: '#be123c',
}

/** What each LayoutNet class means, in plain words (labels themselves keep their original English names). */
export const LABEL_DESC: Record<string, string> = {
  title: 'Tên bài', author_block: 'Tên tác giả, đơn vị, email', abstract_block: 'Đoạn tóm tắt (Abstract)',
  keywords_block: 'Dòng từ khoá (Keywords)', section_heading: 'Tiêu đề các mục, mục con', body_text: 'Đoạn văn thân bài',
  caption: 'Chú thích hình/bảng (Fig. 1. …, Table 1. …)', figure: 'Chữ nằm bên trong hình', table: 'Chữ nằm trong bảng',
  equation: 'Công thức toán', references_block: 'Danh mục tài liệu tham khảo',
  ignore: 'Phần không cần kiểm tra: header, số trang, chú thích chân trang',
}

/** Display order of the 12 LayoutNet classes: reading order of a paper, "ignore" last. */
export const LABEL_ORDER = ['title', 'author_block', 'abstract_block', 'keywords_block', 'section_heading', 'body_text',
  'caption', 'figure', 'table', 'equation', 'references_block', 'ignore']

export const SEVERITY_VI = { error: 'Lỗi', warning: 'Cảnh báo', info: 'Gợi ý' } as const

export const STATUS_VI: Record<string, string> = {
  pass: 'Đạt', fail: 'Không đạt', not_applicable: 'Không áp dụng', disabled: 'Đã tắt', error: 'Lỗi rule',
}

export const STAGE_VI: Record<string, string> = {
  parse: 'Đọc file PDF', layout: 'Nhận diện bố cục trang', structure: 'Ghép thành cấu trúc bài', format: 'Đối chiếu với chuẩn LNCS', consistency: 'Kiểm tra trường (Model 2 + Model 3)',
}

export const SECTION_VI: Record<string, string> = {
  introduction: 'Introduction', related_work: 'Related work', method: 'Method', experiments: 'Experiments',
  discussion: 'Discussion', conclusion: 'Conclusion', acknowledgments: 'Acknowledgments',
  disclosure: 'Disclosure', references: 'References', appendix: 'Appendix',
}

export const fmtMs = (ms: number | undefined | null) =>
  ms == null ? '–' : ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`

/** Tabs of one job (JobView tab bar, sidebar, breadcrumbs). */
export const JOB_TABS = [
  { id: 'overview', label: 'Tổng quan', ready: true },
  { id: 'format', label: 'Format', ready: true },
  { id: 'references', label: 'References', ready: true },
  { id: 'consistency', label: 'Consistency', ready: true },
  { id: 'memory', label: 'Memory', ready: true },
]

export function rejectionLabel(r: Rejected): string {
  return r.label || 'Sai mẫu'
}

export function rejectionTitle(r: Rejected): string {
  return r.stage === 'preflight' ? r.title : 'Bài không đúng mẫu chuẩn Springer LNCS'
}
