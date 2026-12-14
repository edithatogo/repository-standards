//! Model-independent disposition for already checked evidence candidates.
//!
//! This preserves rcagent DM02 policy precedence. Callers must establish source,
//! identity, scope and authority checks before supplying these flags. A result
//! is a recommendation, never approval or proof that a model claim is true.
//! No model, parser, solver, network, filesystem or Python runtime is required.
#![forbid(unsafe_code)]

/// Wire-contract identity; package versions follow the normal release contract.
pub const CONTRACT_VERSION: &str = "evidence-gate.v1";

/// Trusted broker observations, never flags accepted directly from model output.
/// All fields must be supplied; there is deliberately no permissive default.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct GateInput {
    pub hard_review: bool,
    pub source_conflict: bool,
    pub privacy_veto: bool,
    pub authority_veto: bool,
    pub all_required_valid: bool,
    pub calibrated: bool,
    pub uncertain: bool,
    pub eligible_continue: bool,
}

/// No variant grants clinical, publication, release or write authority.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Disposition {
    Abstain,
    Escalate,
    CandidateForReview,
    ContinueBoundedStep,
}

impl Disposition {
    /// Existing DM02 spellings, stable within evidence-gate.v1.
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Abstain => "abstain",
            Self::Escalate => "escalate",
            Self::CandidateForReview => "candidate_for_review",
            Self::ContinueBoundedStep => "continue_bounded_step",
        }
    }
}

/// Preserve veto > escalation > uncertainty/validity > bounded continuation.
/// `eligible_continue` is a separately established broker capability; it cannot
/// override a veto, review requirement, invalid evidence or uncertainty.
pub const fn gate_disposition(input: GateInput) -> Disposition {
    if input.privacy_veto || input.authority_veto {
        Disposition::Abstain
    } else if input.hard_review || input.source_conflict {
        Disposition::Escalate
    } else if !input.all_required_valid || !input.calibrated || input.uncertain {
        Disposition::Abstain
    } else if input.eligible_continue {
        Disposition::ContinueBoundedStep
    } else {
        Disposition::CandidateForReview
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn input(bits: u8) -> GateInput {
        GateInput {
            hard_review: bits & 1 != 0,
            source_conflict: bits & 2 != 0,
            privacy_veto: bits & 4 != 0,
            authority_veto: bits & 8 != 0,
            all_required_valid: bits & 16 != 0,
            calibrated: bits & 32 != 0,
            uncertain: bits & 64 != 0,
            eligible_continue: bits & 128 != 0,
        }
    }

    #[test]
    fn all_boolean_inputs_preserve_veto_and_escalation_priority() {
        let mut counts = [0usize; 4];
        for bits in 0..=u8::MAX {
            let flags = input(bits);
            let result = gate_disposition(flags);
            if flags.privacy_veto || flags.authority_veto {
                assert_eq!(result, Disposition::Abstain);
            } else if flags.hard_review || flags.source_conflict {
                assert_eq!(result, Disposition::Escalate);
            }
            let slot = match result {
                Disposition::Abstain => 0,
                Disposition::Escalate => 1,
                Disposition::CandidateForReview => 2,
                Disposition::ContinueBoundedStep => 3,
            };
            counts[slot] += 1;
        }
        // The independently enumerated contract has only two eligible inputs.
        assert_eq!(counts, [206, 48, 1, 1]);
        assert_eq!(gate_disposition(input(48)), Disposition::CandidateForReview);
        assert_eq!(
            gate_disposition(input(176)),
            Disposition::ContinueBoundedStep
        );
    }

    #[test]
    fn wire_names_are_exact_and_never_approval() {
        assert_eq!(CONTRACT_VERSION, "evidence-gate.v1");
        assert_eq!(Disposition::Abstain.as_str(), "abstain");
        assert_eq!(Disposition::Escalate.as_str(), "escalate");
        assert_eq!(
            Disposition::CandidateForReview.as_str(),
            "candidate_for_review"
        );
        assert_eq!(
            Disposition::ContinueBoundedStep.as_str(),
            "continue_bounded_step"
        );
    }
}

