"""
csp.py - phase 4: CSP that chooses the courses of one semester.

Variables : candidate courses (each one is either taken or skipped)
Domains   : {True, False}
Constraints (hard):
  - total credits <= max load for the student's GPA
  - total credits >= target
  - elective slots, summer course limit
  - per-course rules (prerequisites, earned credits, ...) are applied up front by check_course
"""
from rules import (MIN_HOURS, SLOT_LIMITS, SUMMER_MAX_COURSES, SUMMER_MAX_COURSES_GRADUATING,
                   check_course, check_registration, max_credit_hours)


class _NodeLimit(Exception):
    pass


def plan_position(course):
    # Position of the course in the official study plan (used as a priority order)
    if course.level is None:
        return 99
    return (course.level - 1) * 2 + min(course.semester, 2)


def priority_key(student, course):
    # Lower value = more important: failed, then required, then electives, then improvement retakes
    if course.code in student.failed:
        group = 0
    elif course.code in student.passed:
        group = 3
    elif course.kind == "required":
        group = 1
    else:
        group = 2
    return (group, plan_position(course), course.code)


def solve_semester(student, courses, term, target, is_graduating=False,
                   use_mrv=True, use_fc=True, must_take=(), key=None, node_limit=200_000):
    # Finds a set of courses with max_credits >= credits >= target, or returns (None, stats)
    max_credits = max_credit_hours(student.gpa)
    earned = student.earned_credits(courses)

    # Candidates: courses that pass all per-course rules
    cands = [c for c in courses.values() if not check_course(student, c, term, earned)]
    key_fn = key or priority_key
    cands.sort(key=lambda c: key_fn(student, c))
    by_code = {c.code: c for c in cands}
    order = {c.code: i for i, c in enumerate(cands)}

    # Remaining elective slots per kind
    slots = {k: lim - sum(1 for p in student.passed if p in courses and courses[p].kind == k)
             for k, lim in SLOT_LIMITS.items()}
    max_courses = None
    if term == "summer":
        max_courses = SUMMER_MAX_COURSES_GRADUATING if is_graduating else SUMMER_MAX_COURSES

    def uses_slot(c):
        # A retaken (already passed) elective does not use a new slot
        return c.kind in SLOT_LIMITS and c.code not in student.passed

    stats = {"nodes": 0}

    # Must-take courses can only be taken (their domain is {True})
    must = [m for m in must_take if m in by_code]

    # Symmetry breaking: courses with the same credits and slot kind are interchangeable for the
    # constraints, so the taken ones must be a prefix of the priority order inside each class
    members = {}
    for c in cands:
        if c.code in must:
            continue
        members.setdefault((c.kind if uses_slot(c) else "free", c.credits), []).append(c.code)
    class_of = {code: (cls, i) for cls, lst in members.items() for i, code in enumerate(lst)}

    def prune(domains, unassigned, credits, count, slots_left):
        # Forward checking: remove 'True' from domains that can no longer be taken
        new = {k: set(v) for k, v in domains.items()}
        for c in unassigned:
            d = new[c.code]
            if True not in d:
                continue
            if (credits + c.credits > max_credits
                    or (uses_slot(c) and slots_left.get(c.kind, 0) <= 0)
                    or (max_courses is not None and count + 1 > max_courses)):
                d.discard(True)
        return new

    def solve(assigned, domains, credits, count, slots_left):
        stats["nodes"] += 1
        if stats["nodes"] > node_limit:
            raise _NodeLimit()

        unassigned = [c for c in cands if c.code not in assigned]

        # A domain became empty (for example a must-take course no longer fits)
        if any(not domains[c.code] for c in unassigned):
            return None

        # Goal: the load reached the target and every must-take course is taken
        if credits >= target and all(assigned.get(m) for m in must):
            return [code for code, v in assigned.items() if v]
        # Bound: even taking the best remaining courses, the target cannot be reached
        pool = sorted((c.credits for c in unassigned if True in domains[c.code]), reverse=True)
        if max_courses is not None:
            pool = pool[:max_courses - count]          # summer: only a few more courses are allowed
        if credits + sum(pool) < target:
            return None
        if not unassigned:
            return None

        # Variable selection: MRV (smallest domain first), ties broken by priority
        if use_mrv:
            var = min(unassigned, key=lambda c: (len(domains[c.code]), order[c.code]))
        else:
            var = unassigned[0]

        for value in (True, False):                       # try 'take' first
            if value not in domains[var.code]:
                continue
            new_assigned = dict(assigned)
            new_assigned[var.code] = value
            new_credits, new_count, new_slots = credits, count, slots_left
            if value:
                new_credits = credits + var.credits
                new_count = count + 1
                if new_credits > max_credits:
                    continue
                if max_courses is not None and new_count > max_courses:
                    continue
                if uses_slot(var):
                    if slots_left.get(var.kind, 0) <= 0:
                        continue
                    new_slots = dict(slots_left)
                    new_slots[var.kind] -= 1
            rest = [c for c in unassigned if c.code != var.code]
            if use_fc:
                new_domains = prune(domains, rest, new_credits, new_count, new_slots)
            else:
                new_domains = {k: set(v) for k, v in domains.items()}
            if var.code in class_of:
                cls, i = class_of[var.code]
                lst = members[cls]
                forced = lst[:i] if value else lst[i + 1:]
                for m in forced:
                    if m not in new_assigned:
                        new_domains[m] &= ({True} if value else {False})
            result = solve(new_assigned, new_domains, new_credits, new_count, new_slots)
            if result is not None:
                return result
        return None

    domains = {c.code: ({True} if c.code in must else {True, False}) for c in cands}
    if use_fc:
        domains = prune(domains, cands, 0, 0, slots)
    try:
        chosen = solve({}, domains, 0, 0, slots)
    except _NodeLimit:
        chosen = None
    return chosen, stats


def propose_semester(student, courses, term, target_credits=None, is_graduating=False,
                     use_mrv=True, use_fc=True, key=None):
    # Tries the requested load first, then lower loads until a valid selection is found.
    # Must-take courses: failed courses, and (in summer) the field-training courses of the plan.
    max_credits = max_credit_hours(student.gpa)
    wanted = min(target_credits or max_credits, max_credits)
    floor = MIN_HOURS or 1
    must = set(student.failed)
    if term == "summer":
        must |= {c.code for c in courses.values() if c.kind == "required" and c.semester == 3}
    total_nodes = 0
    for must_set in (must, set()):            # second pass: drop the must-take rule if it is impossible
        for target in range(wanted, floor - 1, -1):
            chosen, stats = solve_semester(student, courses, term, target, is_graduating,
                                           use_mrv, use_fc, must_take=must_set, key=key)
            total_nodes += stats["nodes"]
            if chosen:
                # Final check with the Phase 3 rules
                res = check_registration(student, courses, chosen, term, is_graduating)
                if res.valid:
                    return {"courses": sorted(chosen, key=lambda c: (key or priority_key)(student, courses[c])),
                            "credits": res.total_credits, "target": target,
                            "nodes": total_nodes, "result": res}
        if not must:
            break
    return {"courses": [], "credits": 0, "target": None, "nodes": total_nodes, "result": None}


def print_proposal(p, courses):
    if not p["courses"]:
        print("No valid selection found")
        return
    for code in p["courses"]:
        print(f"  {code:8} {courses[code].name:50} {courses[code].credits} cr")
    print(f"Total: {p['credits']} credits | nodes visited: {p['nodes']}")
