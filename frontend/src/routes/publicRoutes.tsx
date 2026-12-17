import React from 'react';
import { Route } from 'react-router-dom';
import {
  AdminLoginPage,
  LandingPage,
  LoginPage,
  PasswortForgotPage,
  PasswortResetPage,
  RechtskompassPage,
} from '../pages';
import { DemoVideosPage } from '../pages/DemoVideosPage';

export const publicRoutes = (
  <>
    <Route path="/landing" element={<LandingPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/admin/login" element={<AdminLoginPage />} />
    <Route path="/demo-videos" element={<DemoVideosPage />} />
    <Route path="/rechtskompass" element={<RechtskompassPage />} />
    <Route path="/passwort-vergessen" element={<PasswortForgotPage />} />
    <Route path="/passwort-reset" element={<PasswortResetPage />} />
  </>
);
