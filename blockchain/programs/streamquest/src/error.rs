use anchor_lang::prelude::*;

#[error_code]
pub enum StreamQuestError {
    #[msg("The platform is paused")]
    Paused,
    #[msg("Expected a six-decimal reward mint or the nine-decimal native SOL mint")]
    InvalidMintDecimals,
    #[msg("The fee exceeds the allowed maximum")]
    InvalidFee,
    #[msg("Invalid authority or destination")]
    InvalidAuthority,
    #[msg("Invalid quest deadlines")]
    InvalidDeadlines,
    #[msg("The quest is in the wrong state")]
    InvalidState,
    #[msg("The deadline has passed or has not started")]
    Deadline,
    #[msg("The amount must be positive")]
    InvalidAmount,
    #[msg("Arithmetic overflow or underflow")]
    Arithmetic,
    #[msg("The quest is not funded")]
    Unfunded,
    #[msg("The rules or evidence hash cannot be zero")]
    InvalidHash,
    #[msg("This contribution has already been refunded")]
    AlreadyRefunded,
    #[msg("Outstanding liabilities prevent account closure")]
    OutstandingLiability,
}
