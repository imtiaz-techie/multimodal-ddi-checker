export function formatPrice(item) {
  if (item?.unit_price === null || item?.unit_price === undefined) return "Price unavailable";
  return `৳ ${Number(item.unit_price).toFixed(2)} ${item.unit_basis || ""}`;
}

export default function Price({ item }) {
  return <span className={item?.unit_price == null ? "muted" : ""}>{formatPrice(item)}</span>;
}
