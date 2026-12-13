// Own ports, so e2e runs don't clash with `pnpm dev` or `docker compose up`.
export const API_PORT = 8100;
export const WEB_PORT = 3100;
export const API_URL = `http://localhost:${API_PORT}`;
export const WEB_URL = `http://localhost:${WEB_PORT}`;
