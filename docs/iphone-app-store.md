# MCE Quotes in the App Store: building on the Mac

`ios-app/` is the iPhone app. It is a thin native shell (Capacitor 9) around the
live site, https://quotes.usemce.com. Everything the site does, the app does:
- sign-in by emailed code;
- dealers;
- the voice assistant;
- Share PDF;
- the phone layout.

**Every deploy of the site updates the app.** Build and upload a new version only
when something in `ios-app/` changes: the icon, the version, a native feature.

MCE's Apple Developer enrollment: ID XD5YM2W94R, Midwest Custom Engineering, Inc.,
account apple@usemce.com.

## 1. One-time setup on the Mac
1. Install **Xcode** from the Mac App Store. It is large; let it finish, then open
   it once so it installs its components.
2. Install **Node.js 24 LTS** from nodejs.org. Capacitor 9 needs Node 24 or newer.
3. Get the code and set up the app:
   ```bash
   git clone https://github.com/JasonShipley/CRM.git
   cd CRM/ios-app
   npm ci
   npx cap sync ios
   npx cap open ios        # opens the project in Xcode
   ```

## 2. Once Apple approves the enrollment
1. **Xcode → Settings → Accounts → +** and sign in with apple@usemce.com.
2. In the project, select the **App** target → **Signing & Capabilities**.
   - Leave **Automatically manage signing** ticked.
   - Set **Team** to Midwest Custom Engineering, Inc.
   - The bundle identifier is already `com.usemce.quotes`.
3. In **App Store Connect** (appstoreconnect.apple.com), go to **Apps → + → New
   App**:
   - Platform: iOS;
   - Name: MCE Quotes;
   - Bundle ID: com.usemce.quotes (it appears once Xcode has signed in);
   - SKU: MCEQUOTES1;
   - User access: Full.

## 3. Build and send to TestFlight
1. In Xcode, set the run destination to **Any iOS Device (arm64)**.
2. **Product → Archive.** When the Organizer opens, choose **Distribute App →
   App Store Connect → Upload**, and accept the defaults.
3. After about 10–30 minutes the build appears in App Store Connect under
   **TestFlight**.
   - Add MCE staff as **Internal Testers**. That allows up to 100 people on the
     team, with no Apple review.
   - Each tester installs **TestFlight** from the App Store and accepts the
     invite.
4. For the next upload, raise **Build** (and **Version** for a real release)
   under the App target → **General**.

## 4. Before dealers get it
External TestFlight testers, an **Unlisted** App Store listing, or an Apple
Business Manager custom app all go through **Apple review**. Apple turns down
apps that are only a website (guideline 4.2). So before submitting, add at least
one thing only an app can do. The natural one is **push notifications** for
quote activity, such as a customer opening a proposal or a dealer saving a draft.
That is the next piece of work.

## What is in `ios-app/`
- **`capacitor.config.json`**:
  - opens https://quotes.usemce.com;
  - adds `MCEQuotesApp` to the user agent. The site
    (`renderer/templates/_app_head.html`) reads that, shows the proposal page's
    back / Edit / Share PDF bar, and hides the "Add to Home Screen" banner;
  - keeps navigation on app-bound domains.
- **`www/`**: `index.html` hands straight over to the site. `offline.html` is
  shown when the site can't be reached at launch; its **Try again** goes back to
  the site.
- **`ios/App/App/Info.plist`**:
  - the microphone permission text, needed for the voice assistant;
  - `WKAppBoundDomains` (quotes.usemce.com), so the offline service worker runs
    inside the app;
  - the display name;
  - no-encryption-export (standard HTTPS only).
- **Icon and launch screen** come from `renderer/assets/icons/make_icons.py`,
  which writes the opaque 1024 App Store icon and the black MCE launch image into
  the Xcode project.
- **The app is iPhone only.** An iPad runs it as an iPhone app, so no iPad
  screenshots are needed for review.

`renderer/tests/test_ios_wrapper.py` checks all of the above without a Mac.

**To change Capacitor:** run `npm install @capacitor/core@X @capacitor/ios@X
@capacitor/cli@X --save-exact`, then `npx cap sync ios`, and commit the lockfile.
