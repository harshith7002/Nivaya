import LegalPage, { List, Mail, Section } from "@/components/LegalPage.jsx";

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy policy"
      updated="15 December 2026"
      intro="Nivaya helps students and early-career researchers find legitimate places to publish. We collect as little as we can, we don't sell your data, and you can ask us to delete it at any time."
    >
      <Section title="What we collect">
        <List>
          <li>
            <strong>Your Google account basics</strong>, if you sign in: your name, email address and profile
            picture link. We only offer Google sign-in, and we never see your Google password.
          </li>
          <li>
            <strong>Reports you submit</strong>, such as where you published, the outcome, review time, fees,
            your institution and its country, and any link or comment you add. Reports may be shown publicly in aggregate (for example,
            "acceptance rate at this venue"), and you choose what goes in them.
          </li>
          <li>
            <strong>Your public profile</strong>, if you set one up: username, institution (with its country and
            ROR id), branch, graduation year,
            LinkedIn and GitHub links, and the papers you list (title, venue, year, outcome and a DOI, IEEE Xplore or
            arXiv link). This is public at nivaya.xyz/u/your-username, including your Google name and picture,
            unless you make the profile private. You can also hide your institution or rejected papers. We never
            host PDFs.
          </li>
          <li>
            <strong>DOI checks</strong>: when you add a DOI, we look it up on Crossref's public API (only the DOI is
            sent) and compare the listed authors with your Google name to mark "Verified author".
          </li>
          <li>
            <strong>Waitlist emails</strong> you give us on the home page.
          </li>
          <li>
            <strong>Anonymous usage counts</strong>: each time someone runs the venue finder we record the time,
            the country Cloudflare reports for the request, whether you were signed in, and your browser family
            (for example "Chrome"). We don't record your IP address, your full browser details, who you are or
            what you searched for. We use these counts only to see how Nivaya is used.
          </li>
          <li>
            <strong>Basic technical data</strong>: your IP address is used briefly to rate-limit requests and may
            appear in our hosting provider's server logs.
          </li>
        </List>
      </Section>

      <Section title="Project ideas and abstracts">
        <p>
          When you use the venue finder, the idea or abstract you paste is sent to Groq's API to extract keywords
          and write your paper outline. We don't store the ideas you submit unless you choose to save them.
        </p>
        <p>Please don't paste anything confidential, such as unpublished results you can't share.</p>
      </Section>

      <Section title="Who processes data for us">
        <p>We use these providers to run Nivaya. Each handles data only to provide its service to us:</p>
        <List>
          <li>
            <strong>Supabase</strong>: database and Google sign-in. Stores your profile, reports and waitlist
            email.
          </li>
          <li>
            <strong>Render</strong>: hosts our backend server, which handles your requests.
          </li>
          <li>
            <strong>Cloudflare</strong>: serves the website you're looking at.
          </li>
          <li>
            <strong>Groq</strong>: receives the project ideas and abstracts you submit, to extract keywords and
            generate outlines.
          </li>
          <li>
            <strong>ROR</strong> (ror.org): when you search for your institution, our server sends the search text
            to ROR's public registry. Nothing else about you is sent.
          </li>
        </List>
        <p>
          These providers may store or process data outside your country. Where the GDPR applies, we rely on the
          safeguards they offer for international transfers, such as standard contractual clauses.
        </p>
      </Section>

      <Section title="What we don't do">
        <List>
          <li>We don't sell or rent your data to anyone.</li>
          <li>We don't use advertising or third-party tracking cookies.</li>
          <li>
            We don't store uploaded papers. Profiles and reports hold links only (for example a DOI), never PDFs.
          </li>
        </List>
        <p>
          Your browser stores your sign-in session locally so you stay signed in. Signing out removes it.
        </p>
      </Section>

      <Section title="Deleting your data">
        <p>
          To delete your account and everything linked to it, email <Mail subject="Delete my Nivaya account" /> from
          the Google address you signed in with. To leave the waitlist, email us from that address. We'll confirm
          once it's done.
        </p>
      </Section>

      <Section title="Your rights under the GDPR (EU, EEA and UK)">
        <p>
          If you're in the European Union, the European Economic Area or the United Kingdom, the General Data
          Protection Regulation (GDPR, or the UK GDPR) gives you these rights over your personal data:
        </p>
        <List>
          <li>
            <strong>Access</strong>: ask for a copy of the data we hold about you.
          </li>
          <li>
            <strong>Correction</strong>: fix anything that's wrong. Most of it you can edit yourself in Settings.
          </li>
          <li>
            <strong>Deletion</strong>: ask us to erase your account, reports, papers and waitlist email.
          </li>
          <li>
            <strong>Restriction and objection</strong>: ask us to stop or limit using your data.
          </li>
          <li>
            <strong>Portability</strong>: get your data in a machine-readable format (JSON).
          </li>
          <li>
            <strong>Withdrawing consent</strong>: where we rely on your consent (for example the waitlist), you can
            withdraw it at any time.
          </li>
          <li>
            <strong>Complaint</strong>: you can complain to your local data protection authority. We'd appreciate
            the chance to sort it out first.
          </li>
        </List>
        <p>
          <strong>How we use your data lawfully.</strong> We process your sign-in, profile, reports and papers to
          provide the service you asked for (contract). We use your waitlist email because you gave it to us
          (consent). We use IP addresses briefly to rate-limit requests and keep the service secure (legitimate
          interests). We keep anonymous usage counts to understand how the service is used (legitimate interests).
        </p>
        <p>
          <strong>How long we keep it.</strong> Account data, reports and papers stay until you delete them or ask
          us to. Waitlist emails stay until you leave the list. We don't keep your abstracts.
        </p>
        <p>
          <strong>How to use these rights.</strong> Email <Mail subject="GDPR request" /> from the address linked to
          your account and say what you'd like. For deletion, use <Mail subject="Delete my Nivaya account" />. We
          reply within one month, and we may ask you to confirm the request comes from you. It costs nothing.
        </p>
      </Section>

      <Section title="Contact">
        <p>
          Questions about your data or this policy: <Mail />. If we change this policy in a meaningful way, we'll
          update the date above.
        </p>
      </Section>
    </LegalPage>
  );
}
