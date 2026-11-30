# Copyright 2025 Tecnativa
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from openupgradelib import openupgrade


def _update_pos_payment_method_journal(env):
    """From now on, a journal is required when the transactions aren't splitted. If we
    don't set a journal in these cases, the session closing won't be made properly for
    these methods. Cash payment methos already had a jornal set, but bank ones didn't.
    """
    # `type` is computed from `journal_id`, so here every method without a journal
    # is "pay_later" and filtering by type="bank" finds none. The bank methods are
    # the ones that were not cash in 14.0 (`is_cash_count` is stored).
    if openupgrade.column_exists(env.cr, "pos_payment_method", "old_journal_id"):
        # The 13.0 end-migration created one method per former POS journal, kept
        # that journal in old_journal_id and set it only on the cash ones. The
        # bank ones get their own former journal back.
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE pos_payment_method ppm
            SET journal_id = aj.id
            FROM account_journal aj
            WHERE aj.id = ppm.old_journal_id
                AND aj.type = 'bank'
                AND aj.company_id = ppm.company_id
                AND ppm.journal_id IS NULL
                AND NOT COALESCE(ppm.split_transactions, FALSE)
                AND NOT COALESCE(ppm.is_cash_count, FALSE)
            """,
        )
    env.cr.execute(
        """
        SELECT id FROM pos_payment_method
        WHERE journal_id IS NULL
            AND NOT COALESCE(split_transactions, FALSE)
            AND NOT COALESCE(is_cash_count, FALSE)
        ORDER BY id
        """
    )
    payment_methods = env["pos.payment.method"].browse(
        [row[0] for row in env.cr.fetchall()]
    )
    for i, method in enumerate(payment_methods):
        method.journal_id = env["account.journal"].create(
            {
                "type": "bank",
                "name": f"[openupgrade] Journal for {method.name}",
                "code": "POS%s" % i,
                "company_id": method.company_id.id,
                "sequence": 99,
            }
        )


@openupgrade.migrate()
def migrate(env, version):
    _update_pos_payment_method_journal(env)
