import React from "react";
import { Bookmark, Compass, Disc3, SlidersHorizontal } from "lucide-react";

export function Navbar({
  currentPage,
  onNavigate,
  seedCount,
  hasAnalysis,
  hasRecommendations,
  savedCount,
}) {
  const navItems = [
    { id: "home", label: "1. Select Seeds", icon: Disc3, disabled: false, badge: seedCount || null },
    { id: "editor", label: "2. Tune Profile", icon: SlidersHorizontal, disabled: !hasAnalysis },
    { id: "results", label: "3. Recommendations", icon: Compass, disabled: !hasRecommendations },
    { id: "saved", label: "Saved", icon: Bookmark, disabled: false, badge: savedCount || null },
  ];

  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">TM</div>
        <div>
          <p className="brand-title">TuneMatch</p>
          <p className="brand-subtitle">User-Steerable Content-Based Music Discovery</p>
        </div>
      </div>

      <nav className="nav-steps" aria-label="Primary Navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-pill ${currentPage === item.id ? "active" : ""}`}
              disabled={item.disabled}
              onClick={() => onNavigate(item.id)}
            >
              <Icon size={15} />
              <span>{item.label}</span>
              {item.badge !== null && item.badge !== undefined && (
                <span className="badge accent">{item.badge}</span>
              )}
            </button>
          );
        })}
      </nav>
    </header>
  );
}
