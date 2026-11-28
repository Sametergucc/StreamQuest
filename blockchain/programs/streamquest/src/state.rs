use anchor_lang::prelude::*;

pub const CREATED: u8 = 0;
pub const FUNDED: u8 = 1;
pub const SELECTED: u8 = 2;
pub const ACCEPTED: u8 = 3;
pub const VERIFIED_SUCCESS: u8 = 4;
pub const REFUNDABLE: u8 = 5;
pub const PAID: u8 = 6;
pub const REFUNDED: u8 = 7;

#[account]
#[derive(InitSpace)]
pub struct PlatformConfig {
    pub admin: Pubkey,
    pub authorized_verifier: Pubkey,
    pub coordinator: Pubkey,
    pub fee_recipient: Pubkey,
    pub reward_mint: Pubkey,
    pub platform_fee_bps: u16,
    pub paused: bool,
    pub bump: u8,
}

#[account]
#[derive(InitSpace)]
pub struct Quest {
    pub quest_id: u64,
    pub creator: Pubkey,
    pub streamer: Pubkey,
    pub verifier: Pubkey,
    pub reward_mint: Pubkey,
    pub rules_hash: [u8; 32],
    pub evidence_hash: [u8; 32],
    pub total_funded: u64,
    pub outstanding_liability: u64,
    pub open_contributions: u32,
    pub fee_bps: u16,
    pub created_at: i64,
    pub funding_deadline: i64,
    pub selection_deadline: i64,
    pub acceptance_deadline: i64,
    pub completion_deadline: i64,
    pub verification_deadline: i64,
    pub accepted_at: i64,
    pub status: u8,
    pub bump: u8,
}

#[account]
#[derive(InitSpace)]
pub struct Contribution {
    pub quest: Pubkey,
    pub contributor: Pubkey,
    pub amount: u64,
    pub refunded: bool,
    pub bump: u8,
}
