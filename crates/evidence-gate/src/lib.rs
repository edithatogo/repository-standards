//! Model-independent disposition for already checked evidence candidates.
//!
//! This preserves rcagent DM02 policy precedence. Callers must establish source,
//! identity, scope and authority checks before supplying these flags. A result
//! is a recommendation, never approval or proof that a model claim is true.
//! No model, parser, solver, network, filesystem or Python runtime is required.
#![forbid(unsafe_code)]

/// Wire-contract identity; package versions follow the normal release contract.
pub const CONTRACT_VERSION: &str = "evidence-gate.v1";

/// Additive explanation identity; the existing disposition contract is unchanged.
pub const EXPLANATION_CONTRACT_VERSION: &str = "evidence-gate-explanation.v1";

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

/// A checked condition in the precedence tier that decided the disposition.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GateReason {
    PrivacyVeto,
    AuthorityVeto,
    HardReview,
    SourceConflict,
    RequiredEvidenceInvalid,
    Uncalibrated,
    Uncertain,
    ReviewCandidate,
    EligibleContinue,
}

impl GateReason {
    /// Stable codes within evidence-gate-explanation.v1; no source text is emitted.
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::PrivacyVeto => "privacy_veto",
            Self::AuthorityVeto => "authority_veto",
            Self::HardReview => "hard_review",
            Self::SourceConflict => "source_conflict",
            Self::RequiredEvidenceInvalid => "required_evidence_invalid",
            Self::Uncalibrated => "uncalibrated",
            Self::Uncertain => "uncertain",
            Self::ReviewCandidate => "review_candidate",
            Self::EligibleContinue => "eligible_continue",
        }
    }
}

/// Reasons explain the selected precedence tier, not every active condition.
/// They neither authenticate the caller's observations nor confer action authority.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExplainedDisposition {
    pub disposition: Disposition,
    pub reasons: Vec<GateReason>,
}

/// Explain the existing policy without changing or mutating its checked inputs.
///
/// A lower-priority condition is intentionally absent when a veto or required
/// review decides the result. Callers may compare separately labelled hypothetical
/// inputs, but a hypothetical result must not replace the accepted assessment.
pub fn explain_disposition(input: GateInput) -> ExplainedDisposition {
    let disposition = gate_disposition(input);
    let conditions: &[(bool, GateReason)] = match disposition {
        Disposition::Abstain if input.privacy_veto || input.authority_veto => &[
            (input.privacy_veto, GateReason::PrivacyVeto),
            (input.authority_veto, GateReason::AuthorityVeto),
        ],
        Disposition::Escalate => &[
            (input.hard_review, GateReason::HardReview),
            (input.source_conflict, GateReason::SourceConflict),
        ],
        Disposition::Abstain => &[
            (
                !input.all_required_valid,
                GateReason::RequiredEvidenceInvalid,
            ),
            (!input.calibrated, GateReason::Uncalibrated),
            (input.uncertain, GateReason::Uncertain),
        ],
        Disposition::CandidateForReview => &[(true, GateReason::ReviewCandidate)],
        Disposition::ContinueBoundedStep => &[(true, GateReason::EligibleContinue)],
    };
    ExplainedDisposition {
        disposition,
        reasons: conditions
            .iter()
            .filter_map(|&(active, reason)| active.then_some(reason))
            .collect(),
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

    #[test]
    fn explanations_identify_the_decisive_conditions_without_lower_priority_noise() {
        let cases: &[(u8, Disposition, &[&str])] = &[
            (
                255,
                Disposition::Abstain,
                &["privacy_veto", "authority_veto"],
            ),
            (11, Disposition::Abstain, &["authority_veto"]),
            (
                3,
                Disposition::Escalate,
                &["hard_review", "source_conflict"],
            ),
            (65, Disposition::Escalate, &["hard_review"]),
            (2, Disposition::Escalate, &["source_conflict"]),
            (
                0,
                Disposition::Abstain,
                &["required_evidence_invalid", "uncalibrated"],
            ),
            (
                64,
                Disposition::Abstain,
                &["required_evidence_invalid", "uncalibrated", "uncertain"],
            ),
            (32, Disposition::Abstain, &["required_evidence_invalid"]),
            (16, Disposition::Abstain, &["uncalibrated"]),
            (112, Disposition::Abstain, &["uncertain"]),
            (48, Disposition::CandidateForReview, &["review_candidate"]),
            (
                176,
                Disposition::ContinueBoundedStep,
                &["eligible_continue"],
            ),
        ];
        assert_eq!(EXPLANATION_CONTRACT_VERSION, "evidence-gate-explanation.v1");
        for &(bits, expected, reasons) in cases {
            let flags = input(bits);
            let assessment = explain_disposition(flags);
            assert_eq!(assessment.disposition, expected, "input {bits}");
            assert_eq!(
                assessment
                    .reasons
                    .iter()
                    .map(|reason| reason.as_str())
                    .collect::<Vec<_>>(),
                reasons,
                "input {bits}"
            );
            assert_eq!(flags, input(bits), "assessment must not mutate input");
        }
    }
}
