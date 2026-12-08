#include <math.h>
#include "ess_controller.h"

static double clampd(double x, double lo, double hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}
static double maxd(double a, double b) { return a > b ? a : b; }
static double mind(double a, double b) { return a < b ? a : b; }

static void power_limits(const ESSParams *p, double E, double *max_dis, double *max_chg) {
    double E_min = p->soc_min * p->E0;
    double E_max = p->soc_max * p->E0;
    double band  = p->soc_taper * p->E0;

    double taper_dis = clampd((E - E_min) / band, 0.0, 1.0);
    double taper_chg = clampd((E_max - E) / band, 0.0, 1.0);

    double cap_dis = maxd(E - E_min, 0.0) * 3600.0 / p->Ts * p->eta_dis;
    double cap_chg = maxd(E_max - E, 0.0) * 3600.0 / p->Ts / p->eta_chg;

    *max_dis = mind(p->P_rated * taper_dis, cap_dis);
    *max_chg = mind(p->P_rated * taper_chg, cap_chg);
}

void ess_reset(ESSState *s) { s->I = 0.0; s->P_cmd = 0.0; }

double ess_step(ESSState *s, const ESSParams *p, double P_net, double E) {
    double max_dis, max_chg;
    power_limits(p, E, &max_dis, &max_chg);
    double step = p->rate_limit * p->Ts;

    /* bad measurement: ramp command to zero */
    if (isnan(P_net) || isnan(E) || fabs(P_net) > 1e9) {
        s->P_cmd -= clampd(s->P_cmd, -step, step);
        return s->P_cmd;
    }

    /* 1) error with deadband */
    double dP = P_net - p->P_ref;
    if (dP > p->deadband)       dP -= p->deadband;
    else if (dP < -p->deadband) dP += p->deadband;
    else                        dP = 0.0;

    /* 2) shaving */
    double P_dis = maxd(p->kp * dP + s->I, 0.0);

    /* 3) recharging */
    double P_chg = 0.0;
    double headroom = (p->P_ref - p->chg_margin) - P_net;
    if (headroom > 0.0 && P_dis <= 0.0)
        P_chg = mind(p->k_chg * headroom, p->chg_frac * p->P_rated);

    double P_wanted = P_dis - P_chg;

    /* 4) rate limit */
    double P_cmd = s->P_cmd + clampd(P_wanted - s->P_cmd, -step, step);

    /* 5) battery limits */
    P_cmd = clampd(P_cmd, -max_chg, max_dis);

    /* 6) integrator with anti-windup */
    if (p->ki > 0.0 && P_wanted > 0.0)
        s->I += p->Ts * (p->ki * dP + (P_cmd - P_wanted));
    else if (p->ki > 0.0)
        s->I += p->Ts * p->ki * dP;
    s->I = clampd(s->I, 0.0, p->P_rated);

    s->P_cmd = P_cmd;
    return P_cmd;
}