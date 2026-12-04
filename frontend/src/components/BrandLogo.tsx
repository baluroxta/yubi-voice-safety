import React from "react";

export const BrandLogo: React.FC<{ className?: string }> = ({ className = "w-9 h-9" }) => {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 40 40"
      fill="none"
      className={className}
      aria-label="Yubi Voice Safety Logo"
    >
      <rect width="40" height="40" rx="10" fill="#1E293B" />
      <path
        d="M20 5.5L31.5 10.2V19.4C31.5 26.8 26.6 32.8 20 35C13.4 32.8 8.5 26.8 8.5 19.4V10.2L20 5.5Z"
        fill="#0F172A"
        stroke="#6366F1"
        strokeWidth="2"
      />
      <rect x="13.5" y="17.5" width="2.4" height="6" rx="1.2" fill="#38BDF8" />
      <rect x="17.3" y="13.5" width="2.4" height="14" rx="1.2" fill="#FFFFFF" />
      <rect x="21.1" y="15.5" width="2.4" height="10" rx="1.2" fill="#818CF8" />
      <rect x="24.9" y="18" width="2.4" height="5" rx="1.2" fill="#34D399" />
    </svg>
  );
};
