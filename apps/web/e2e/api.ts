import { createApiClient } from "@/lib/api/client";

import { API_URL } from "./env";

// Typed client for setting up and resetting state in the e2e API.
export const api = createApiClient({ baseUrl: API_URL });

export async function resetDatabase() {
  const { data, error } = await api.GET("/profiles");
  if (error) throw new Error(`GET /profiles failed: ${JSON.stringify(error)}`);
  // Deleting a profile cascades to its items and bullets.
  for (const profile of data) {
    const { response } = await api.DELETE("/profiles/{profile_id}", {
      params: { path: { profile_id: profile.id } },
    });
    if (!response.ok) throw new Error(`DELETE profile: ${response.status}`);
  }
}
