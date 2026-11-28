import argparse
import json

from application.use_cases.insurance_renewals import RenewalMetrics


def main():
    parser = argparse.ArgumentParser(
        description="Compare aggregate renewal follow-up counts for baseline and pilot cohorts",
        allow_abbrev=False,
    )
    parser.add_argument("--baseline-expired", type=int, required=True)
    parser.add_argument("--baseline-on-time", type=int, required=True)
    parser.add_argument("--baseline-unknown", type=int, required=True)
    parser.add_argument("--pilot-expired", type=int, required=True)
    parser.add_argument("--pilot-on-time", type=int, required=True)
    args = parser.parse_args()

    if not 0 <= args.baseline_on_time <= args.baseline_expired:
        parser.error("baseline on-time count must be between zero and baseline expiries")
    if not 0 <= args.baseline_unknown <= args.baseline_expired - args.baseline_on_time:
        parser.error("baseline unknown count cannot overlap on-time records or exceed expiries")
    if not 0 <= args.pilot_on_time <= args.pilot_expired:
        parser.error("pilot on-time count must be between zero and pilot expiries")

    baseline_rate = None
    if args.baseline_unknown == 0:
        baseline = RenewalMetrics(args.baseline_expired, args.baseline_on_time)
        baseline_rate = baseline.followed_up_percentage
    pilot = RenewalMetrics(args.pilot_expired, args.pilot_on_time)
    pilot_rate = pilot.followed_up_percentage
    delta = None
    if baseline_rate is not None and pilot_rate is not None:
        delta = round(pilot_rate - baseline_rate, 2)

    print(json.dumps({
        "baseline_expired_count": args.baseline_expired,
        "baseline_followed_up_on_time_count": args.baseline_on_time,
        "baseline_unknown_count": args.baseline_unknown,
        "baseline_followed_up_percentage": baseline_rate,
        "pilot_expired_count": pilot.expired_count,
        "pilot_followed_up_on_time_count": pilot.followed_up_on_time_count,
        "pilot_followed_up_percentage": pilot_rate,
        "difference_percentage_points": delta,
    }))


if __name__ == "__main__":
    main()
