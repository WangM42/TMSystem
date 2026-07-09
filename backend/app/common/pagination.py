"""列表接口通用分页：从 querystring 解析 page / page_size 并做上下界裁剪。"""


def parse_pagination_args(args):
    """page 至少为 1；page_size 限制在 1～100。"""
    page = args.get("page", 1, type=int)
    page_size = args.get("page_size", 10, type=int)
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    return page, page_size


def build_pagination_data(result):
    """将 Flask-SQLAlchemy Pagination 转为前端表格常用结构。"""
    return {
        "items": [item.to_dict() for item in result.items],
        "page": result.page,
        "page_size": result.per_page,
        "total": result.total,
        "pages": result.pages,
    }


def build_legacy_list_data(items, page, page_size, total):
    """Build list data with both current and legacy item aliases."""
    return {
        "items": items,
        "data": items,
        "list": items,
        "rows": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }
