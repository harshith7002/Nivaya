import { Link } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar.jsx";
import { VerificationBadge } from "@/components/profile/PaperList.jsx";

function initials(name, username) {
  const parts = (name || username || "").split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "?";
}

/** One accepted paper in the /explore feed (or on a venue page). */
export default function FeedItem({ paper, showVenue = true }) {
  const s = paper.student;
  return (
    <li className="py-4 first:pt-0 last:pb-0">
      {paper.link ? (
        <a
          href={paper.link}
          target="_blank"
          rel="noopener noreferrer"
          className="group font-serif text-base font-semibold leading-snug text-ink decoration-saffron decoration-2 underline-offset-4 hover:underline"
        >
          {paper.title}
          <ExternalLink className="ml-1 inline size-3.5 align-baseline text-ink-3" aria-hidden="true" />
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
      ) : (
        <p className="font-serif text-base font-semibold leading-snug text-ink">{paper.title}</p>
      )}

      <p className="mt-1 text-sm text-ink-2">
        {showVenue && paper.venue_name && (
          <>
            {paper.venue_id ? (
              <Link to={`/venues/${paper.venue_id}`} className="text-ink-2 underline-offset-2 hover:text-accent-700 hover:underline">
                {paper.venue_name}
              </Link>
            ) : (
              paper.venue_name
            )}
            {" · "}
          </>
        )}
        <span className="data">{paper.year}</span>
      </p>

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
        <Link to={`/u/${s.username}`} className="flex min-h-11 min-w-0 items-center gap-2 text-sm hover:underline sm:min-h-8">
          <Avatar className="size-6">
            {s.avatar_url && <AvatarImage src={s.avatar_url} alt="" referrerPolicy="no-referrer" />}
            <AvatarFallback className="bg-accent-50 text-xs font-semibold text-accent-700">
              {initials(s.full_name, s.username)}
            </AvatarFallback>
          </Avatar>
          <span className="truncate">
            <span className="font-medium text-ink">{s.full_name || s.username}</span>
            {(s.college || s.branch) && (
              <span className="text-ink-3"> · {[s.college, s.branch].filter(Boolean).join(" · ")}</span>
            )}
          </span>
        </Link>
        <VerificationBadge verification={paper.verification} />
      </div>
    </li>
  );
}
