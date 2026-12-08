#ifndef ESS_CONTROLLER_H
#define ESS_CONTROLLER_H

#ifdef _WIN32
  #ifdef ESS_BUILD_DLL
    #define ESS_API __declspec(dllexport)
  #else
    #define ESS_API __declspec(dllimport)
  #endif
#else
  #define ESS_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    double Ts, P_ref, P_rated, E0, rate_limit;
    double kp, ki;
    double soc_min, soc_max, soc_taper;
    double eta_dis, eta_chg;
    double deadband, chg_margin, k_chg, chg_frac;
} ESSParams;

typedef struct {
    double I;
    double P_cmd;
} ESSState;

ESS_API void   ess_reset(ESSState *s);
ESS_API double ess_step(ESSState *s, const ESSParams *p, double P_net, double E);

#ifdef __cplusplus
}
#endif
#endif