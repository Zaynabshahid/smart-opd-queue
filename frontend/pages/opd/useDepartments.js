import { useEffect, useState } from "react";

import { api } from "../../components/api.js";

// Departments and doctors come from the backend, never hard coded.
export function useDoctors() {
  const [doctors, setDoctors] = useState([]);
  const [error, setError] = useState(null);
  useEffect(() => {
    api.get("/doctors").then(setDoctors, (err) => setError(err.message));
  }, []);
  const departments = [...new Set(doctors.map((d) => d.department))].sort();
  return { doctors, departments, error };
}
