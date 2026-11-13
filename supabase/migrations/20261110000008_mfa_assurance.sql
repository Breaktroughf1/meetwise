-- RR-5: TOTP MFA. Once a user has a verified factor, the API must refuse tokens that were not
-- upgraded with a second factor (JWT claim aal = 'aal1'). The API role cannot read auth.*, so a
-- narrow SECURITY DEFINER function answers one question for the CURRENT user only (auth.uid()
-- from request.jwt.claims): no parameter, so it cannot be used to probe other accounts.
-- plpgsql so the body is not resolved at creation time (GoTrue creates auth.mfa_factors).

create or replace function public.current_user_requires_aal2()
returns boolean
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  return exists (
    select 1 from auth.mfa_factors f
    where f.user_id = auth.uid() and f.status = 'verified'
  );
end $$;

revoke all on function public.current_user_requires_aal2() from public, anon, authenticated;
grant execute on function public.current_user_requires_aal2() to meetwise_api;
