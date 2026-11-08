"""PGLayoutNet: layout and section recognition for PaperGuard."""

# The Roboflow export keeps an empty supercategory at YOLO id 0; the 12 real classes follow it.
CLASS_NAMES = [
    "abstract_block",
    "author_block",
    "body_text",
    "caption",
    "equation",
    "figure",
    "ignore",
    "keywords_block",
    "references_block",
    "section_heading",
    "table",
    "title",
]
YOLO_ID_OFFSET = 1
NO_LABEL = -1
