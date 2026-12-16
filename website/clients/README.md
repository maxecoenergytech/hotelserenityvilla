# Multi-Client Website Configuration

Each client property has its own JSON config under `website/clients/` (never store secrets or guest/financial data here).

## Onboard a New Client
1. Copy `template.config.json` to `clients/<client-slug>.config.json` and edit:
   - `property`: name, tagline, hero text
   - `contact`: address, phone, `whatsappNumber`, email, hours
   - `portal.baseUrl`: e.g. `https://portal.clienthotel.com` (all portal login, enquiry, POS, and report links are derived automatically unless overridden)
   - `rooms`: room types, descriptions, starting rates (`rateFrom`, `currency`)
   - `restaurant.categories`: menu categories, items, descriptions, prices
2. Apply the client config and build:
   ```bash
   cd website
   npm run use-client -- clients/<client-slug>.config.json
   npm run build
   ```
