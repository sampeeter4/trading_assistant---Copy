export default function Card({ title, children }) {
  return (
    <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-6 shadow-[0_20px_60px_-25px_rgba(15,23,42,0.95)]">
      {title && (
        <h3 className="text-lg font-extrabold mb-4 tracking-tight text-slate-100">
          {title}
        </h3>
      )}
      {children}
    </div>
  );
}
