import v1 from "../../content/formats/v1.json";
import { formatProfileSchema, type FormatProfile } from "./schema";

/** Immutable baseline profile shipped with the code. */
export const DEFAULT_PROFILE: FormatProfile = formatProfileSchema.parse(v1);

export const DEFAULT_PROFILE_ID = "v1";
