# HYKX staff admin

Apply Django migrations and run `python manage.py collectstatic --noinput` when releasing the new admin. The production Docker deployment runs both.

Sign in as a Django superuser at `/admin/`. Under **Members**, open the staff account, enable **Staff status**, confirm the account is active, and assign its groups in **Permissions**. Use individual accounts. Group permissions are additive, so assign multiple groups only when the job calls for them.

| Group | Access |
|---|---|
| HYKX Support | Look up members and view basic membership status, recent workouts, and tickets. Update ticket status and priority. |
| HYKX Content | Create and edit workout content. Add plan days, organize exercises, and publish or unpublish plans. |
| HYKX Billing | Review subscription plans and provider-backed subscription records. |
| HYKX Administrators | All three staff workflows, plus read-only equipment scan review. |
| HYKX Legacy API | Broad administrative API access for staff migrated from the existing staff-only API policy. Review and remove when the legacy API access is no longer needed. |

Django superusers manage accounts, groups, and permissions. Staff roles in the Django admin use Django Groups. The existing admin API also recognizes active legacy team profiles with the Admin or Super Admin role. When removing staff access, disable staff status and review both group memberships and any legacy team profile so access is revoked across both interfaces.

## Day-to-day workflows

- **Support:** Open **Support queue**. Open and pending tickets appear before resolved tickets, with high-priority tickets first within each status. Open a ticket and use its member link for account context. Change Status or Priority and save.
- **Content:** Open **Workout plans** and add a plan. New forms start unpublished. Save any new plan days before assigning exercises to them. The day number controls the sequence shown by the workout API. Use the exercise order to sort exercises within a day. Use the list actions to publish or unpublish selected plans.
- **Billing:** Open **Subscriptions** and search by member email or provider identifier. Subscription records are read-only here. Provider updates continue through the existing subscription integrations.
