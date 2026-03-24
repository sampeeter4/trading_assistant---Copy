const Layout = ({ children }) => {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 text-slate-50 px-4 py-8 md:px-6 md:py-10">
      <div className="max-w-7xl mx-auto">{children}</div>
    </main>
  );
};

export default Layout;
