FIELDS = (
    "order_id",
    "customer_id",
    "product_id",
    "product_name",
    "category",
    "price",
    "quantity",
    "discount",
    "city",
    "currency",
    "status",
    "order_date",
)
RETAIL_FIELDS = (*FIELDS, "customer_segment", "holiday")
SCHEMAS = {frozenset(FIELDS): 1, frozenset(RETAIL_FIELDS): 2}
