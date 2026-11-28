pub mod error;
pub mod state;

use anchor_lang::prelude::*;
use anchor_spl::associated_token::AssociatedToken;
use anchor_spl::token::{self, CloseAccount, Mint, Token, TokenAccount, TransferChecked};
use error::StreamQuestError;
use state::*;

declare_id!("DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r");

#[program]
pub mod streamquest {
    use super::*;

    pub fn initialize_config(
        ctx: Context<InitializeConfig>,
        authorized_verifier: Pubkey,
        coordinator: Pubkey,
        fee_recipient: Pubkey,
        platform_fee_bps: u16,
    ) -> Result<()> {
        let expected_decimals =
            if ctx.accounts.reward_mint.key() == token::spl_token::native_mint::ID {
                9
            } else {
                6
            };
        require!(
            ctx.accounts.reward_mint.decimals == expected_decimals,
            StreamQuestError::InvalidMintDecimals
        );
        require!(platform_fee_bps <= 1_000, StreamQuestError::InvalidFee);
        require!(
            authorized_verifier != Pubkey::default()
                && coordinator != Pubkey::default()
                && fee_recipient != Pubkey::default(),
            StreamQuestError::InvalidAuthority
        );
        let config = &mut ctx.accounts.config;
        config.admin = ctx.accounts.admin.key();
        config.authorized_verifier = authorized_verifier;
        config.coordinator = coordinator;
        config.fee_recipient = fee_recipient;
        config.reward_mint = ctx.accounts.reward_mint.key();
        config.platform_fee_bps = platform_fee_bps;
        config.paused = false;
        config.bump = ctx.bumps.config;
        Ok(())
    }

    pub fn set_pause(ctx: Context<SetPause>, paused: bool) -> Result<()> {
        ctx.accounts.config.paused = paused;
        Ok(())
    }

    pub fn create_quest(
        ctx: Context<CreateQuest>,
        quest_id: u64,
        streamer: Pubkey,
        rules_hash: [u8; 32],
        funding_deadline: i64,
        selection_deadline: i64,
        acceptance_deadline: i64,
        completion_deadline: i64,
        verification_deadline: i64,
    ) -> Result<()> {
        require!(!ctx.accounts.config.paused, StreamQuestError::Paused);
        require!(
            streamer != Pubkey::default(),
            StreamQuestError::InvalidAuthority
        );
        require!(rules_hash != [0; 32], StreamQuestError::InvalidHash);
        let now = Clock::get()?.unix_timestamp;
        require!(
            now < funding_deadline
                && funding_deadline < selection_deadline
                && selection_deadline < acceptance_deadline
                && acceptance_deadline < completion_deadline
                && completion_deadline < verification_deadline,
            StreamQuestError::InvalidDeadlines
        );
        let quest = &mut ctx.accounts.quest;
        quest.quest_id = quest_id;
        quest.creator = ctx.accounts.creator.key();
        quest.streamer = streamer;
        quest.verifier = ctx.accounts.config.authorized_verifier;
        quest.reward_mint = ctx.accounts.reward_mint.key();
        quest.rules_hash = rules_hash;
        quest.evidence_hash = [0; 32];
        quest.total_funded = 0;
        quest.outstanding_liability = 0;
        quest.open_contributions = 0;
        quest.fee_bps = ctx.accounts.config.platform_fee_bps;
        quest.created_at = now;
        quest.funding_deadline = funding_deadline;
        quest.selection_deadline = selection_deadline;
        quest.acceptance_deadline = acceptance_deadline;
        quest.completion_deadline = completion_deadline;
        quest.verification_deadline = verification_deadline;
        quest.accepted_at = 0;
        quest.status = CREATED;
        quest.bump = ctx.bumps.quest;
        Ok(())
    }

    pub fn fund_quest(ctx: Context<FundQuest>, amount: u64) -> Result<()> {
        require!(!ctx.accounts.config.paused, StreamQuestError::Paused);
        require!(amount > 0, StreamQuestError::InvalidAmount);
        let now = Clock::get()?.unix_timestamp;
        let quest = &mut ctx.accounts.quest;
        require!(
            quest.status == CREATED || quest.status == FUNDED,
            StreamQuestError::InvalidState
        );
        require!(now < quest.funding_deadline, StreamQuestError::Deadline);

        let contribution = &mut ctx.accounts.contribution;
        if contribution.amount == 0 {
            contribution.quest = quest.key();
            contribution.contributor = ctx.accounts.contributor.key();
            contribution.refunded = false;
            contribution.bump = ctx.bumps.contribution;
            quest.open_contributions = quest
                .open_contributions
                .checked_add(1)
                .ok_or(StreamQuestError::Arithmetic)?;
        } else {
            require_keys_eq!(
                contribution.quest,
                quest.key(),
                StreamQuestError::InvalidAuthority
            );
            require_keys_eq!(
                contribution.contributor,
                ctx.accounts.contributor.key(),
                StreamQuestError::InvalidAuthority
            );
            require!(!contribution.refunded, StreamQuestError::AlreadyRefunded);
        }
        contribution.amount = contribution
            .amount
            .checked_add(amount)
            .ok_or(StreamQuestError::Arithmetic)?;
        quest.total_funded = quest
            .total_funded
            .checked_add(amount)
            .ok_or(StreamQuestError::Arithmetic)?;
        quest.outstanding_liability = quest
            .outstanding_liability
            .checked_add(amount)
            .ok_or(StreamQuestError::Arithmetic)?;
        quest.status = FUNDED;

        token::transfer_checked(
            CpiContext::new(
                ctx.accounts.token_program.key(),
                TransferChecked {
                    from: ctx.accounts.contributor_token.to_account_info(),
                    mint: ctx.accounts.reward_mint.to_account_info(),
                    to: ctx.accounts.vault.to_account_info(),
                    authority: ctx.accounts.contributor.to_account_info(),
                },
            ),
            amount,
            ctx.accounts.reward_mint.decimals,
        )?;
        Ok(())
    }

    pub fn select_quest(ctx: Context<SelectQuest>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        let now = Clock::get()?.unix_timestamp;
        require!(quest.status == FUNDED, StreamQuestError::InvalidState);
        require!(quest.total_funded > 0, StreamQuestError::Unfunded);
        require!(
            now >= quest.funding_deadline && now < quest.selection_deadline,
            StreamQuestError::Deadline
        );
        quest.status = SELECTED;
        Ok(())
    }

    pub fn accept_quest(ctx: Context<StreamerAction>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(quest.status == SELECTED, StreamQuestError::InvalidState);
        let now = Clock::get()?.unix_timestamp;
        require!(now < quest.acceptance_deadline, StreamQuestError::Deadline);
        quest.accepted_at = now;
        quest.status = ACCEPTED;
        Ok(())
    }

    pub fn reject_quest(ctx: Context<StreamerAction>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(quest.status == SELECTED, StreamQuestError::InvalidState);
        require!(
            Clock::get()?.unix_timestamp < quest.acceptance_deadline,
            StreamQuestError::Deadline
        );
        quest.status = REFUNDABLE;
        Ok(())
    }

    pub fn cancel_quest(ctx: Context<CreatorAction>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(
            quest.status == CREATED || quest.status == FUNDED,
            StreamQuestError::InvalidState
        );
        require!(
            Clock::get()?.unix_timestamp < quest.funding_deadline,
            StreamQuestError::Deadline
        );
        quest.status = REFUNDABLE;
        Ok(())
    }

    pub fn mark_refundable(ctx: Context<SelectQuest>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(quest.status == FUNDED, StreamQuestError::InvalidState);
        require!(
            Clock::get()?.unix_timestamp >= quest.funding_deadline,
            StreamQuestError::Deadline
        );
        quest.status = REFUNDABLE;
        Ok(())
    }

    pub fn submit_verification(
        ctx: Context<SubmitVerification>,
        evidence_hash: [u8; 32],
        success: bool,
    ) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(quest.status == ACCEPTED, StreamQuestError::InvalidState);
        require!(
            Clock::get()?.unix_timestamp < quest.verification_deadline,
            StreamQuestError::Deadline
        );
        require!(evidence_hash != [0; 32], StreamQuestError::InvalidHash);
        quest.evidence_hash = evidence_hash;
        quest.status = if success {
            VERIFIED_SUCCESS
        } else {
            REFUNDABLE
        };
        Ok(())
    }

    pub fn settle_success(ctx: Context<SettleSuccess>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(
            quest.status == VERIFIED_SUCCESS,
            StreamQuestError::InvalidState
        );
        let total = quest.outstanding_liability;
        require!(total > 0, StreamQuestError::Unfunded);
        let fee = u64::try_from(
            (total as u128)
                .checked_mul(quest.fee_bps as u128)
                .ok_or(StreamQuestError::Arithmetic)?
                / 10_000,
        )
        .map_err(|_| StreamQuestError::Arithmetic)?;
        let payout = total.checked_sub(fee).ok_or(StreamQuestError::Arithmetic)?;
        let id_bytes = quest.quest_id.to_le_bytes();
        let bump = [quest.bump];
        let seeds: &[&[u8]] = &[b"quest", quest.creator.as_ref(), &id_bytes, &bump];
        let signer = &[seeds];
        transfer_from_vault(
            &ctx.accounts.token_program,
            &ctx.accounts.vault,
            &ctx.accounts.reward_mint,
            &ctx.accounts.streamer_token,
            quest,
            payout,
            signer,
        )?;
        if fee > 0 {
            transfer_from_vault(
                &ctx.accounts.token_program,
                &ctx.accounts.vault,
                &ctx.accounts.reward_mint,
                &ctx.accounts.fee_token,
                quest,
                fee,
                signer,
            )?;
        }
        quest.outstanding_liability = 0;
        quest.status = PAID;
        Ok(())
    }

    pub fn claim_refund(ctx: Context<ClaimRefund>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        require!(quest.status == REFUNDABLE, StreamQuestError::InvalidState);
        let contribution = &mut ctx.accounts.contribution;
        require!(!contribution.refunded, StreamQuestError::AlreadyRefunded);
        require!(contribution.amount > 0, StreamQuestError::InvalidAmount);
        let amount = contribution.amount;
        let id_bytes = quest.quest_id.to_le_bytes();
        let bump = [quest.bump];
        let seeds: &[&[u8]] = &[b"quest", quest.creator.as_ref(), &id_bytes, &bump];
        token::transfer_checked(
            CpiContext::new_with_signer(
                ctx.accounts.token_program.key(),
                TransferChecked {
                    from: ctx.accounts.vault.to_account_info(),
                    mint: ctx.accounts.reward_mint.to_account_info(),
                    to: ctx.accounts.contributor_token.to_account_info(),
                    authority: quest.to_account_info(),
                },
                &[seeds],
            ),
            amount,
            ctx.accounts.reward_mint.decimals,
        )?;
        contribution.refunded = true;
        quest.outstanding_liability = quest
            .outstanding_liability
            .checked_sub(amount)
            .ok_or(StreamQuestError::Arithmetic)?;
        if quest.outstanding_liability == 0 {
            quest.status = REFUNDED;
        }
        Ok(())
    }

    pub fn expire_quest(ctx: Context<ExpireQuest>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        let now = Clock::get()?.unix_timestamp;
        let expired = match quest.status {
            CREATED | FUNDED => now >= quest.selection_deadline,
            SELECTED => now >= quest.acceptance_deadline,
            ACCEPTED => now >= quest.verification_deadline,
            _ => false,
        };
        require!(expired, StreamQuestError::Deadline);
        quest.status = REFUNDABLE;
        Ok(())
    }

    pub fn close_contribution(ctx: Context<CloseContribution>) -> Result<()> {
        let quest = &mut ctx.accounts.quest;
        let contribution = &ctx.accounts.contribution;
        require!(
            quest.status == PAID
                || (quest.status == REFUNDABLE || quest.status == REFUNDED)
                    && contribution.refunded,
            StreamQuestError::InvalidState
        );
        quest.open_contributions = quest
            .open_contributions
            .checked_sub(1)
            .ok_or(StreamQuestError::Arithmetic)?;
        Ok(())
    }

    pub fn close_quest(ctx: Context<CloseQuest>) -> Result<()> {
        let quest = &ctx.accounts.quest;
        require!(
            quest.status == PAID
                || quest.status == REFUNDED
                || (quest.status == REFUNDABLE && quest.total_funded == 0),
            StreamQuestError::InvalidState
        );
        require!(
            quest.outstanding_liability == 0
                && quest.open_contributions == 0
                && ctx.accounts.vault.amount == 0,
            StreamQuestError::OutstandingLiability
        );
        let id_bytes = quest.quest_id.to_le_bytes();
        let bump = [quest.bump];
        let seeds: &[&[u8]] = &[b"quest", quest.creator.as_ref(), &id_bytes, &bump];
        token::close_account(CpiContext::new_with_signer(
            ctx.accounts.token_program.key(),
            CloseAccount {
                account: ctx.accounts.vault.to_account_info(),
                destination: ctx.accounts.creator.to_account_info(),
                authority: quest.to_account_info(),
            },
            &[seeds],
        ))?;
        Ok(())
    }
}

fn transfer_from_vault<'info>(
    token_program: &Program<'info, Token>,
    vault: &Account<'info, TokenAccount>,
    mint: &Account<'info, Mint>,
    destination: &Account<'info, TokenAccount>,
    quest: &Account<'info, Quest>,
    amount: u64,
    signer: &[&[&[u8]]],
) -> Result<()> {
    token::transfer_checked(
        CpiContext::new_with_signer(
            token_program.key(),
            TransferChecked {
                from: vault.to_account_info(),
                mint: mint.to_account_info(),
                to: destination.to_account_info(),
                authority: quest.to_account_info(),
            },
            signer,
        ),
        amount,
        mint.decimals,
    )
}

#[derive(Accounts)]
pub struct InitializeConfig<'info> {
    #[account(mut)]
    pub admin: Signer<'info>,
    #[account(address = crate::ID, constraint = program.programdata_address()? == Some(program_data.key()) @ StreamQuestError::InvalidAuthority)]
    pub program: Program<'info>,
    #[account(constraint = program_data.upgrade_authority_address == Some(admin.key()) @ StreamQuestError::InvalidAuthority)]
    pub program_data: Account<'info, ProgramData>,
    #[account(init, payer = admin, space = 8 + PlatformConfig::INIT_SPACE, seeds = [b"config"], bump)]
    pub config: Account<'info, PlatformConfig>,
    pub reward_mint: Account<'info, Mint>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct SetPause<'info> {
    #[account(mut, seeds = [b"config"], bump = config.bump, has_one = admin)]
    pub config: Account<'info, PlatformConfig>,
    pub admin: Signer<'info>,
}

#[derive(Accounts)]
#[instruction(quest_id: u64)]
pub struct CreateQuest<'info> {
    #[account(mut)]
    pub creator: Signer<'info>,
    #[account(seeds = [b"config"], bump = config.bump, has_one = reward_mint)]
    pub config: Account<'info, PlatformConfig>,
    pub reward_mint: Account<'info, Mint>,
    #[account(init, payer = creator, space = 8 + Quest::INIT_SPACE, seeds = [b"quest", creator.key().as_ref(), &quest_id.to_le_bytes()], bump)]
    pub quest: Account<'info, Quest>,
    #[account(init, payer = creator, associated_token::mint = reward_mint, associated_token::authority = quest)]
    pub vault: Account<'info, TokenAccount>,
    pub token_program: Program<'info, Token>,
    pub associated_token_program: Program<'info, AssociatedToken>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct FundQuest<'info> {
    #[account(mut)]
    pub contributor: Signer<'info>,
    #[account(seeds = [b"config"], bump = config.bump, has_one = reward_mint)]
    pub config: Account<'info, PlatformConfig>,
    pub reward_mint: Account<'info, Mint>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = reward_mint)]
    pub quest: Account<'info, Quest>,
    #[account(init_if_needed, payer = contributor, space = 8 + Contribution::INIT_SPACE, seeds = [b"contribution", quest.key().as_ref(), contributor.key().as_ref()], bump)]
    pub contribution: Account<'info, Contribution>,
    #[account(mut, token::mint = reward_mint, token::authority = contributor)]
    pub contributor_token: Account<'info, TokenAccount>,
    #[account(mut, associated_token::mint = reward_mint, associated_token::authority = quest)]
    pub vault: Account<'info, TokenAccount>,
    pub token_program: Program<'info, Token>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct SelectQuest<'info> {
    #[account(seeds = [b"config"], bump = config.bump, has_one = coordinator)]
    pub config: Account<'info, PlatformConfig>,
    pub coordinator: Signer<'info>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump)]
    pub quest: Account<'info, Quest>,
}

#[derive(Accounts)]
pub struct StreamerAction<'info> {
    pub streamer: Signer<'info>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = streamer)]
    pub quest: Account<'info, Quest>,
}

#[derive(Accounts)]
pub struct CreatorAction<'info> {
    pub creator: Signer<'info>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = creator)]
    pub quest: Account<'info, Quest>,
}

#[derive(Accounts)]
pub struct SubmitVerification<'info> {
    #[account(seeds = [b"config"], bump = config.bump, has_one = authorized_verifier)]
    pub config: Account<'info, PlatformConfig>,
    pub authorized_verifier: Signer<'info>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, constraint = quest.verifier == authorized_verifier.key() @ StreamQuestError::InvalidAuthority)]
    pub quest: Account<'info, Quest>,
}

#[derive(Accounts)]
pub struct SettleSuccess<'info> {
    #[account(seeds = [b"config"], bump = config.bump, has_one = reward_mint)]
    pub config: Account<'info, PlatformConfig>,
    pub reward_mint: Account<'info, Mint>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = reward_mint)]
    pub quest: Account<'info, Quest>,
    #[account(mut, associated_token::mint = reward_mint, associated_token::authority = quest)]
    pub vault: Account<'info, TokenAccount>,
    #[account(mut, token::mint = reward_mint, token::authority = quest.streamer)]
    pub streamer_token: Account<'info, TokenAccount>,
    #[account(mut, token::mint = reward_mint, token::authority = config.fee_recipient)]
    pub fee_token: Account<'info, TokenAccount>,
    pub token_program: Program<'info, Token>,
}

#[derive(Accounts)]
pub struct ClaimRefund<'info> {
    pub contributor: Signer<'info>,
    pub reward_mint: Account<'info, Mint>,
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = reward_mint)]
    pub quest: Account<'info, Quest>,
    #[account(mut, seeds = [b"contribution", quest.key().as_ref(), contributor.key().as_ref()], bump = contribution.bump, has_one = quest, has_one = contributor)]
    pub contribution: Account<'info, Contribution>,
    #[account(mut, token::mint = reward_mint, token::authority = contributor)]
    pub contributor_token: Account<'info, TokenAccount>,
    #[account(mut, associated_token::mint = reward_mint, associated_token::authority = quest)]
    pub vault: Account<'info, TokenAccount>,
    pub token_program: Program<'info, Token>,
}

#[derive(Accounts)]
pub struct ExpireQuest<'info> {
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump)]
    pub quest: Account<'info, Quest>,
}

#[derive(Accounts)]
pub struct CloseContribution<'info> {
    #[account(mut, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump)]
    pub quest: Account<'info, Quest>,
    #[account(mut, close = contributor, seeds = [b"contribution", quest.key().as_ref(), contributor.key().as_ref()], bump = contribution.bump, has_one = quest, has_one = contributor)]
    pub contribution: Account<'info, Contribution>,
    #[account(mut)]
    pub contributor: Signer<'info>,
}

#[derive(Accounts)]
pub struct CloseQuest<'info> {
    #[account(mut, close = creator, seeds = [b"quest", quest.creator.as_ref(), &quest.quest_id.to_le_bytes()], bump = quest.bump, has_one = creator, has_one = reward_mint)]
    pub quest: Account<'info, Quest>,
    #[account(mut)]
    pub creator: SystemAccount<'info>,
    pub reward_mint: Account<'info, Mint>,
    #[account(mut, associated_token::mint = reward_mint, associated_token::authority = quest)]
    pub vault: Account<'info, TokenAccount>,
    pub token_program: Program<'info, Token>,
}
