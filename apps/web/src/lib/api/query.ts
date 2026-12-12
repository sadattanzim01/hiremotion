import createQueryClient from "openapi-react-query";

import { api } from "./client";

export const $api = createQueryClient(api);
