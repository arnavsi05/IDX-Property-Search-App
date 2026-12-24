import { Routes, Route } from "react-router-dom";
import NavBar from "./components/NavBar";
import ErrorBoundary from "./components/ErrorBoundary";
import ListingsPage from "./pages/ListingsPage";
import PropertyDetailPage from "./pages/PropertyDetailPage";
import FavoritesPage from "./pages/FavoritesPage";
import AssistantPage from "./pages/AssistantPage";
import "./App.css";

function App() {
  return (
    <ErrorBoundary>
      <NavBar />
      {window.location.port === "5051" && <div style={{textAlign:"center", padding:10,background:"#e6f4ed"}}>
        Synthetic demo &middot; <a href="/assistant">Natural language search</a>
      </div>}

      <Routes>
        <Route path="/assistant" element={<AssistantPage />} />
        <Route path="/" element={<ListingsPage />} />
        <Route path="/property/:id" element={<PropertyDetailPage />} />
        <Route path="/favorites" element={<FavoritesPage />} />
      </Routes>
    </ErrorBoundary>
  );
}

export default App;
