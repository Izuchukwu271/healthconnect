// Who sees which area. The server enforces the same rules; this only shapes the menu and buttons.
export const isAuthority = (u) => u.facility_kind === "regulator";

export const can = {
  inventory: (u) => !isAuthority(u),
  inventoryWrite: (u) => ["admin", "inventory_officer"].includes(u.role),
  recalls: () => true,
  recallsIssue: (u) => isAuthority(u) && ["safety_officer", "admin"].includes(u.role),
  recallsAct: (u) => !isAuthority(u) && ["safety_officer", "inventory_officer", "facility_manager", "admin"].includes(u.role),
  patients: (u) => !isAuthority(u) && ["clinician", "lab_personnel"].includes(u.role),
  billing: (u) => !isAuthority(u) && ["clinician", "lab_personnel", "facility_manager", "admin"].includes(u.role),
  takePayments: (u) => ["clinician", "lab_personnel"].includes(u.role),
  priceList: (u) => ["lab_personnel", "admin"].includes(u.role),
  surveillance: (u) =>
    isAuthority(u)
      ? ["surveillance_officer", "admin"].includes(u.role)
      : ["clinician", "facility_manager", "surveillance_officer"].includes(u.role),
  analyst: (u) => isAuthority(u) && ["surveillance_officer", "admin"].includes(u.role),
  reporter: (u) => !isAuthority(u) && ["clinician", "facility_manager", "surveillance_officer"].includes(u.role),
  summaryPatients: (u) => ["clinician", "lab_personnel", "facility_manager", "admin"].includes(u.role),
  administration: (u) => ["admin", "auditor"].includes(u.role),
  manageUsers: (u) => u.role === "admin",
};
