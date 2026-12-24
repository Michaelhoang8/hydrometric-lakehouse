-- Every check is one view. Each returns the result ids it has a problem with, and why.
-- Amounts are in micrograms per litre unless the unit is cloudiness (NTU).

-- 1. "Not detected", but the test could not have seen a harmful amount.
CREATE VIEW blind AS
SELECT r.id, 'could not see below ' || r.limit_amount || ' ug/L, guideline is ' || g.amount AS why
FROM result r JOIN guideline g USING (substance)
WHERE r.kind = 'routine' AND r.found = 0 AND r.limit_amount > g.amount;

-- 2. A blank is a bottle of clean water that travels with the samples. If the lab finds something
--    in the blank, a similar amount in a sample taken that day may have come from the bottle.
CREATE VIEW blank AS
SELECT r.id, 'only ' || ROUND(r.amount / MAX(b.amount), 1) || ' times what was in the clean-water blank' AS why
FROM result r JOIN result b
  ON b.kind = 'blank' AND b.org = r.org AND b.taken = r.taken AND b.substance = r.substance
 AND b.fraction = r.fraction AND b.base = r.base AND b.amount > 0
WHERE r.kind = 'routine' AND r.found = 1 AND r.amount > 0
GROUP BY r.id HAVING r.amount < 5 * MAX(b.amount);

-- 3. Two bottles filled at the same place and time should agree within 20 percent.
CREATE VIEW pair AS
SELECT MIN(r.id) AS id, d.id AS twin, r.substance, r.amount AS a, d.amount AS b, r.base,
       200.0 * ABS(r.amount - d.amount) / (r.amount + d.amount) AS gap
FROM result d JOIN result r
  ON d.kind = 'duplicate' AND r.kind = 'routine' AND r.org = d.org AND r.place = d.place AND r.taken = d.taken
 AND r.substance = d.substance AND r.fraction = d.fraction AND r.form = d.form AND r.depth = d.depth AND r.base = d.base
WHERE r.found = 1 AND d.found = 1 AND r.amount > 0 AND d.amount > 0
  -- Near the detection limit a big percentage gap means little, so ask for five times the limit.
  AND r.amount >= 5 * COALESCE(r.limit_amount, 0) AND d.amount >= 5 * COALESCE(d.limit_amount, 0)
GROUP BY d.id;
CREATE VIEW twins AS
SELECT id, 'two bottles of the same water read ' || a || ' and ' || b AS why FROM pair WHERE gap > 20;

-- 4. The dissolved part cannot be more than the total.
CREATE VIEW parts AS
SELECT d.id, 'dissolved ' || d.amount || ' is more than the total ' || MAX(t.amount) AS why
FROM result d JOIN result t
  ON t.org = d.org AND t.place = d.place AND t.taken = d.taken AND t.substance = d.substance AND t.depth = d.depth
 AND t.form = d.form AND t.base = d.base AND t.fraction = 'total' AND t.kind = 'routine' AND t.found = 1
WHERE d.fraction = 'dissolved' AND d.kind = 'routine' AND d.found = 1
GROUP BY d.id HAVING d.amount > 1.1 * MAX(t.amount);

-- 5. Tested before it was collected.
CREATE VIEW dates AS
SELECT id, 'tested ' || tested || ', collected ' || taken AS why
FROM result WHERE tested <> '' AND tested < taken;

-- 6. Kept too long before testing. Limits from 40 CFR 136, Table II, unless the method sets its own.
CREATE VIEW late AS
SELECT id, 'waited ' || waited || ' days, limit is ' || days AS why FROM (
  SELECT r.id, CAST(julianday(r.tested) - julianday(r.taken) AS INT) AS waited,
         COALESCE((SELECT m.days FROM method_holding m WHERE m.substance = r.substance AND r.method LIKE m.method || '%'), h.days) AS days
  FROM result r JOIN holding h USING (substance)
  WHERE r.kind = 'routine' AND r.tested >= r.taken) WHERE waited > days;

-- 7. Reported as an exact amount although it is under the test's own limit, with no "estimated" mark.
CREATE VIEW exact AS
SELECT id, 'reported ' || amount || ', limit is ' || limit_amount AS why
FROM result
WHERE found = 1 AND amount > 0 AND amount < limit_amount * 0.999 AND qualifier NOT LIKE '%J%' AND qualifier NOT LIKE '%E%';

-- 8. The same line sent twice.
CREATE VIEW repeated AS
SELECT id, 'same sample, substance and value as an earlier line' AS why FROM (
  SELECT id, ROW_NUMBER() OVER (PARTITION BY org, sample, kind, place, taken, depth, substance, fraction, form, value, unit,
    condition, qualifier, limit_kind, limit_value, limit_unit, method, tested ORDER BY id) AS n FROM result) WHERE n > 1;
