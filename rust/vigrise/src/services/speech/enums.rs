use crate::common::open_enum::open_enum;

open_enum! {
  /// Audio formats a synthesis can be returned in.
  AudioFormat {
    /// WAV container.
    Wav => "wav",
    /// Raw signed 16-bit little-endian mono PCM.
    Pcm => "pcm",
    /// MP3.
    Mp3 => "mp3",
    /// Opus in an Ogg container.
    Opus => "opus",
  }
}

open_enum! {
  /// How a generation was requested.
  GenerationSource {
    /// `synthesize`.
    Sync => "sync",
    /// `synthesize_stream`.
    Stream => "stream",
    /// A job.
    Job => "job",
  }
}

open_enum! {
  /// Whether a generation holds all of its audio.
  GenerationStatus {
    /// The audio is complete.
    Complete => "complete",
    /// The audio stopped before the end.
    Incomplete => "incomplete",
  }
}

open_enum! {
  /// Progress of a job.
  JobStatus {
    /// Waiting for a worker.
    Queued => "queued",
    /// Being synthesized.
    Running => "running",
    /// Finished with audio.
    Succeeded => "succeeded",
    /// Finished with an error.
    Failed => "failed",
    /// Cancelled before it finished.
    Cancelled => "cancelled",
  }
}

impl JobStatus {
  /// Whether the job will not change any more.
  pub fn is_finished(&self) -> bool {
    matches!(self, Self::Succeeded | Self::Failed | Self::Cancelled)
  }
}

open_enum! {
  /// Where a voice comes from.
  VoiceKind {
    /// A built-in voice.
    System => "system",
    /// A voice cloned in the project.
    Cloned => "cloned",
  }
}

open_enum! {
  /// How the speaker of a reference recording relates to the person cloning the voice.
  Relationship {
    /// The speaker is the person cloning the voice.
    Own => "self",
    /// The speaker authorized the cloning.
    Authorized => "authorized",
  }
}
