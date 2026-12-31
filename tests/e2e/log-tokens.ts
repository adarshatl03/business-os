import { readFileSync } from "node:fs";

const API_LOG = "/tmp/businessos-e2e-api.log";
const SECRET_LINE = /^[A-Za-z0-9._~+/=-]+$/;

function isSecretLine(value: string): boolean {
  return value.length >= 8 && SECRET_LINE.test(value);
}

export async function latestTokenFor(
  email: string,
  marker: string,
  tokenLine = 1,
): Promise<string> {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const log = readFileSync(API_LOG, "utf8");
    const recipient = `To: ${email}`;
    const recipientIndex = log.lastIndexOf(recipient);
    if (recipientIndex >= 0) {
      const slice = log.slice(recipientIndex);
      const markerIndex = slice.indexOf(marker);
      if (markerIndex >= 0) {
        const secrets = slice
          .slice(markerIndex)
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(isSecretLine);
        const token = secrets[tokenLine - 1];
        if (token) {
          return token;
        }
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Could not find token for ${email} after "${marker}"`);
}
