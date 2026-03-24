import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router-dom";
import Navbar from "./components/Navbar";
import Analyze from "./pages/Analyze";
import AnalyzeDetail from "./pages/AnalyzeDetail";
import Portfolio from "./pages/Portfolio";
import Trades from "./pages/Trades";
import Backtest from "./pages/Backtest";

function App() {
  return (
    <Router>
      <Navbar />
      <Routes>
        <Route path="/" element={<Navigate to="/analyze" replace />} />
        <Route path="/analyze" element={<Analyze />} />
        <Route path="/analyze/:symbol" element={<AnalyzeDetail />} />
        <Route path="/portfolio" element={<Portfolio />} />
        <Route path="/trades" element={<Trades />} />
        <Route path="/backtest" element={<Backtest />} />
      </Routes>
    </Router>
  );
}

export default App;
