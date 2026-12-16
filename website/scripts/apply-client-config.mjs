import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const websiteRoot = path.resolve(__dirname, "..");

const inputArg = process.argv[2];
if (!inputArg) {
  console.error("Usage: npm run use-client -- <path-to-client-config.json>");
  process.exit(1);
}

const sourcePath = path.isAbsolute(inputArg)
  ? inputArg
  : path.resolve(websiteRoot, inputArg);

if (!fs.existsSync(sourcePath)) {
  console.error(`Client config file not found: ${sourcePath}`);
  process.exit(1);
}

const raw = JSON.parse(fs.readFileSync(sourcePath, "utf-8"));

const requiredChecks = [
  ["property.name", raw?.property?.name],
  ["property.tagline", raw?.property?.tagline],
  ["contact.address", raw?.contact?.address],
  ["contact.phone", raw?.contact?.phone],
  ["contact.whatsappNumber", raw?.contact?.whatsappNumber],
  ["contact.email", raw?.contact?.email],
  ["portal.baseUrl", raw?.portal?.baseUrl],
];

const missing = requiredChecks.filter(([, val]) => !val || String(val).trim() === "");
if (missing.length > 0) {
  console.error(
    `Missing required fields in ${inputArg}: ${missing.map(([k]) => k).join(", ")}`
  );
  process.exit(1);
}

if (!Array.isArray(raw.rooms) || raw.rooms.length === 0) {
  console.error(`Missing or empty 'rooms' array in ${inputArg}`);
  process.exit(1);
}

if (!Array.isArray(raw?.restaurant?.categories) || raw.restaurant.categories.length === 0) {
  console.error(`Missing or empty 'restaurant.categories' array in ${inputArg}`);
  process.exit(1);
}

const baseUrl = String(raw.portal.baseUrl).replace(/\/+$/, "");
const cleanPhone = String(raw.contact.phone).replace(/[^\d+]/g, "");

const normalized = {
  ...raw,
  property: {
    shortName: raw.property.name,
    heroTitle: raw.property.name,
    heroSubtitle: raw.property.tagline,
    ...raw.property,
  },
  contact: {
    phoneHref: `tel:${cleanPhone}`,
    whatsappDisplay: raw.contact.phone,
    ...raw.contact,
  },
  portal: {
    baseUrl,
    enquiryWebFormUrl: `${baseUrl}/enquiry`,
    staffLoginUrl: `${baseUrl}/login`,
    managerDashboardUrl: `${baseUrl}/app/executive-view`,
    guestPortalUrl: `${baseUrl}/guest`,
    restaurantPosUrl: `${baseUrl}/pos`,
    ...raw.portal,
    reports: {
      overviewUrl: `${baseUrl}/app/executive-view`,
      occupancyUrl: `${baseUrl}/app/query-report/Room%20Occupancy`,
      revenueUrl: `${baseUrl}/app/query-report/Daily%20Revenue%20Summary`,
      restaurantSalesUrl: `${baseUrl}/app/query-report/Restaurant%20Sales%20by%20Item`,
      outstandingFoliosUrl: `${baseUrl}/app/query-report/Outstanding%20Folios`,
      ...(raw.portal.reports || {}),
    },
  },
};

const targetPath = path.join(websiteRoot, "src", "data", "site.config.json");
fs.writeFileSync(targetPath, `${JSON.stringify(normalized, null, 2)}\n`, "utf-8");
console.log(`Applied client config '${normalized.property.name}' -> ${targetPath}`);
