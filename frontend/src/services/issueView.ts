const ISSUE_LABELS: Record<string, string> = {
  PRODUCT_QUALITY: "Chất lượng sản phẩm",
  SHIPPING_LOGISTICS: "Giao hàng và vận chuyển",
  CUSTOMER_SERVICE_RETURNS: "Dịch vụ khách hàng và đổi trả",
  PRICING_PROMOTIONS: "Giá cả và khuyến mãi",
};

export function getIssueLabel(issueType: string): string {
  return ISSUE_LABELS[issueType] || "";
}

// Hide legacy OTHER results and unrecognized groups in review/issue views.
export function getClassifiedIssues<T extends { issue_type: string }>(
  issues?: readonly T[] | null,
): T[] {
  return (issues || []).filter(issue =>
    Object.prototype.hasOwnProperty.call(ISSUE_LABELS, issue.issue_type),
  );
}
