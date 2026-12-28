use crate::common::open_enum::open_enum;

open_enum! {
  /// State of a component, and the worst of them for a page.
  ComponentStatus {
    /// Works.
    Operational => "operational",
    /// Works slower or worse than usual.
    Degraded => "degraded",
    /// Fails for a part of the requests or users.
    PartialOutage => "partial_outage",
    /// Does not work.
    MajorOutage => "major_outage",
    /// Under planned maintenance.
    Maintenance => "maintenance",
    /// Its monitors have no result.
    NoData => "no_data",
  }
}

open_enum! {
  /// Where the status of a component comes from.
  StatusSource {
    /// A person set it.
    Person => "person",
    /// An active maintenance.
    Maintenance => "maintenance",
    /// Its monitors.
    Monitor => "monitor",
    /// The provider it follows.
    Provider => "provider",
    /// Nothing decides it.
    Default => "default",
  }
}

open_enum! {
  /// How much an incident affects.
  Impact {
    /// No effect.
    None => "none",
    /// A small effect.
    Minor => "minor",
    /// A large effect.
    Major => "major",
    /// The most severe.
    Critical => "critical",
  }
}

open_enum! {
  /// Progress of an incident.
  IncidentState {
    /// The cause is being looked for.
    Investigating => "investigating",
    /// The cause is known.
    Identified => "identified",
    /// A fix is being watched.
    Monitoring => "monitoring",
    /// Over.
    Resolved => "resolved",
  }
}

open_enum! {
  /// Which incidents a list holds.
  IncidentFilter {
    /// Incidents that are not resolved.
    Open => "open",
    /// Resolved incidents.
    Resolved => "resolved",
  }
}

open_enum! {
  /// Who wrote an incident update.
  UpdateAuthor {
    /// A person, in the console or through the API.
    Person => "person",
    /// A monitor.
    Monitor => "monitor",
  }
}

open_enum! {
  /// Progress of a maintenance.
  MaintenanceState {
    /// Not started.
    Scheduled => "scheduled",
    /// Running.
    InProgress => "in_progress",
    /// Finished.
    Completed => "completed",
    /// Called off.
    Cancelled => "cancelled",
  }
}

open_enum! {
  /// Whether visitors can reach a page.
  PageState {
    /// Not yet published.
    Draft => "draft",
    /// Reachable by visitors.
    Published => "published",
    /// Taken offline by ViGrise.
    Suspended => "suspended",
  }
}

open_enum! {
  /// Who may open a published page.
  Visibility {
    /// Everyone.
    Public => "public",
    /// The visitors the page lists.
    Private => "private",
  }
}

open_enum! {
  /// Language of the fixed texts of a page.
  Language {
    /// English.
    En => "en",
    /// Vietnamese.
    Vi => "vi",
  }
}

open_enum! {
  /// How a subscriber is told.
  Channel {
    /// Email.
    Email => "email",
    /// A signed webhook.
    Webhook => "webhook",
    /// A Slack incoming webhook.
    Slack => "slack",
    /// A Microsoft Teams incoming webhook.
    Teams => "teams",
  }
}

open_enum! {
  /// Whether a subscriber receives messages.
  SubscriberState {
    /// The address has not confirmed.
    Pending => "pending",
    /// Receives messages.
    Confirmed => "confirmed",
    /// Left.
    Unsubscribed => "unsubscribed",
  }
}

open_enum! {
  /// State of a custom domain.
  DomainState {
    /// Its DNS records are not yet proven.
    Pending => "pending",
    /// Serves the page.
    Active => "active",
    /// A check failed; it still serves.
    Failing => "failing",
    /// Failed for too long and serves no more.
    Stopped => "stopped",
  }
}

open_enum! {
  /// What the last check of a domain found wrong.
  DomainProblem {
    /// The host has no CNAME record.
    NoRecord => "no_record",
    /// The record points elsewhere.
    WrongTarget => "wrong_target",
    /// The host answers with addresses of Cloudflare and shows no CNAME.
    Proxied => "proxied",
    /// The record could not be looked up.
    LookupFailed => "lookup_failed",
    /// Cloudflare has not issued a certificate for the host yet.
    Certificate => "certificate",
    /// Cloudflare could not be reached or refused the host.
    Provider => "provider",
  }
}

open_enum! {
  /// Where the points of a metric come from.
  MetricSource {
    /// The latency of a monitor.
    Monitor => "monitor",
    /// Points the project sends.
    Custom => "custom",
  }
}

open_enum! {
  /// Method a monitor requests its address with.
  MonitorMethod {
    /// `GET`.
    Get => "GET",
    /// `HEAD`.
    Head => "HEAD",
  }
}

open_enum! {
  /// Why the service paused a monitor.
  PausedReason {
    /// The project has more monitors than its plan allows.
    Limit => "limit",
  }
}

open_enum! {
  /// Why a check failed.
  CheckError {
    /// The host name did not resolve.
    Dns => "dns",
    /// No connection.
    Connect => "connect",
    /// The TLS handshake failed.
    Tls => "tls",
    /// No answer in time.
    Timeout => "timeout",
    /// The status was not an expected one.
    Status => "status",
    /// The body did not hold the expected text.
    Body => "body",
    /// The address is not a public one.
    RefusedAddress => "refused_address",
    /// Too many redirects.
    Redirects => "redirects",
  }
}
