export const MAX_ID_BYTES = 5 * 1024 * 1024;
export function validFaydaId(file) {
  return !!file && ['image/jpeg','image/png','application/pdf'].includes(file.type) && file.size > 0 && file.size <= MAX_ID_BYTES;
}
export function normalizePhone(phone) { return phone.trim().replace(/[\s()-]/g,''); }
export function validProfile({name,phone,email}) {
  return name.trim().length > 0 && /^\+?[0-9]{7,15}$/.test(normalizePhone(phone)) && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
}
export function supportPayload(profile, faydaId, answers, details, language) {
  const body = new FormData();
  body.append('fullName',profile.name.trim());
  body.append('phone',normalizePhone(profile.phone));
  body.append('email',profile.email.trim());
  if(faydaId) body.append('faydaId',faydaId);
  body.append('answers',JSON.stringify(answers));
  body.append('details',details.trim());
  body.append('language',language);
  return body;
}
