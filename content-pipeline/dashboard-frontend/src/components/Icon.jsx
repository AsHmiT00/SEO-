export default function Icon({ name, size = 20, filled = false, className = "" }) {
  return (
    <span
      className={`material-symbols-outlined icon ${className}`}
      style={{
        fontSize: size,
        fontVariationSettings: `'FILL' ${filled ? 1 : 0}`,
      }}
    >
      {name}
    </span>
  );
}
