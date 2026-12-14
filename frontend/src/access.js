// Who sees which area. The server enforces the same rules; this only shapes the menu.
export const isAuthority = (u) => u.facility_kind === "regulator";

export const can = {
  inventory: (u) => !isAuthority(u),
  recalls: () => true,
  patients: (u) => ["clinician", "lab_personnel"].includes(u.role),
  surveillance: (u) =>
    isAuthority(u)
      ? ["surveillance_officer", "admin"].includes(u.role)
      : ["clinician", "facility_manager", "surveillance_officer"].includes(u.role),
  summaryPatients: (u) => ["clinician", "lab_personnel", "facility_manager", "admin"].includes(u.role),
  administration: (u) => u.role === "admin",
};
