import { Link } from "react-router-dom";
import LegalPage, { List, Mail, Section } from "@/components/LegalPage.jsx";

export default function Terms() {
  return (
    <LegalPage
      title="Terms of use"
      updated="14 December 2026"
      intro="These terms are short on purpose. By using Nivaya you agree to them. If you don't agree, please don't use the service."
    >
      <Section title="What Nivaya is">
        <p>
          Nivaya suggests conferences and journals that match your project, shows risk signals for each, and drafts
          a paper outline. It's a free tool in early access, provided as it is.
        </p>
      </Section>

      <Section title="Risk signals are not verdicts">
        <List>
          <li>
            Badges and reasons are risk signals based on the information we have. They aren't a legal verdict on any
            publisher, and they don't guarantee acceptance, indexing (such as Scopus or Web of Science) or fees.
          </li>
          <li>
            Indexing, fees and deadlines change. Always check the venue's official site before you submit or pay.
          </li>
          <li>
            Outlines are written by an AI model. They're a starting point, and you're responsible for your paper's
            content and originality.
          </li>
        </List>
      </Section>

      <Section title="Your account and what you post">
        <List>
          <li>You sign in with Google. Keep your Google account secure; you're responsible for activity on it.</li>
          <li>
            Reports and profile details must be true to the best of your knowledge. Don't post anything abusive,
            misleading, or that you don't have the right to share.
          </li>
          <li>Share links only (for example a DOI). Don't post copies of papers.</li>
          <li>
            We may hide reports or suspend accounts that break these terms, and we may remove spam without notice.
          </li>
        </List>
      </Section>

      <Section title="Fair use">
        <p>
          Don't overload, scrape or try to break the service. We rate-limit requests to keep Nivaya free for
          everyone.
        </p>
      </Section>

      <Section title="Liability">
        <p>
          We work to keep information accurate but can't promise it's complete or current. We aren't liable for
          decisions you make based on Nivaya, including where you submit or what you pay.
        </p>
      </Section>

      <Section title="Privacy, changes and contact">
        <p>
          How we handle data is in our{" "}
          <Link to="/privacy" className="font-medium text-accent-600 underline underline-offset-2">
            privacy policy
          </Link>
          . We may update these terms; the date above shows the latest version. To delete your account, or for any
          question, email <Mail />.
        </p>
      </Section>
    </LegalPage>
  );
}
