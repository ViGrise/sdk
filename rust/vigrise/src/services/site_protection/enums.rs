use crate::common::open_enum::open_enum;

open_enum! {
  /// Whether a site works.
  SiteState {
    /// Its widget and secrets work.
    Active => "active",
    /// An operator stopped it; it can be read and not changed.
    Suspended => "suspended",
  }
}

open_enum! {
  /// What a visitor sees of the captcha.
  CaptchaMode {
    /// A box, with a step for the visitor when the service asks for one.
    Managed => "managed",
    /// A box without a step for the visitor.
    NonInteractive => "non-interactive",
    /// Nothing.
    Invisible => "invisible",
  }
}

open_enum! {
  /// How much work a captcha asks.
  Strictness {
    /// Less than usual.
    Relaxed => "relaxed",
    /// The usual amount.
    Standard => "standard",
    /// More than usual.
    Strict => "strict",
  }
}

open_enum! {
  /// What happens to a visitor of high risk. `Refuse` acts in mode
  /// `non-interactive` alone.
  HighRiskAction {
    /// They get a challenge.
    Challenge => "challenge",
    /// They are refused.
    Refuse => "refuse",
  }
}

open_enum! {
  /// A kind of challenge.
  CaptchaType {
    /// Work of the browser, without a step for the visitor.
    Background => "background",
    /// A box the visitor ticks.
    Checkbox => "checkbox",
    /// A piece the visitor moves into place.
    Slider => "slider",
  }
}
