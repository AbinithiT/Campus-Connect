import React from "react";

// Official Kongu Engineering College logo attached by the user
export default function KecLogo({ subtitle, stacked = false }) {
  if (stacked) {
    return (
      <div className="kec-logo-stacked">
        <div className="kec-logo-img-wrap">
          <img
            src="/images/kec-official-logo.jpg"
            alt="KEC — Kongu Engineering College"
            className="kec-logo-img-lg"
          />
        </div>
        {subtitle && <div className="kec-brand-sub">{subtitle}</div>}
      </div>
    );
  }

  return (
    <div className="kec-brand">
      <div className="kec-brand-row">
        <div className="kec-logo-img-wrap is-compact">
          <img
            src="/images/kec-official-logo.jpg"
            alt="KEC — Kongu Engineering College"
            className="kec-logo-img-sm"
          />
        </div>
        <div className="kec-brand-text">
          <span className="kec-brand-name">CampusConnect</span>
          {subtitle && <div className="kec-brand-sub">{subtitle}</div>}
        </div>
      </div>
    </div>
  );
}
