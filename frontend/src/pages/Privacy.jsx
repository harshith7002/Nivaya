import LegalPage, { List, Mail, Section } from "@/components/LegalPage.jsx";

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy policy"
      updated="14 December 2026"
      intro="Nivaya helps students find legitimate places to publish. We collect as little as we can, we don't sell your data, and you can ask us to delete it at any time."
    >
      <Section title="What we collect">
        <List>
          <li>
            <strong>Your Google account basics</strong>, if you sign in: your name, email address and profile
            picture link. We only offer Google sign-in, and we never see your Google password.
          </li>
          <li>
            <strong>Reports you submit</strong>, such as where you published, the outcome, review time, fees,
            your college and any link or comment you add. Reports may be shown publicly in aggregate (for example,
            "acceptance rate at this venue"), and you choose what goes in them.
          </li>
          <li>
            <strong>Your public profile</strong>, if you set one up: username, college, branch, graduation year,
            LinkedIn and GitHub links, and the papers you list (title, venue, year, outcome and a DOI, IEEE Xplore or
            arXiv link). This is public at nivaya.xyz/u/your-username, including your Google name and picture,
            unless you make the profile private. You can also hide your college or rejected papers. We never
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
        </List>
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

      <Section title="Contact">
        <p>
          Questions about your data or this policy: <Mail />. If we change this policy in a meaningful way, we'll
          update the date above.
        </p>
      </Section>
    </LegalPage>
  );
}
