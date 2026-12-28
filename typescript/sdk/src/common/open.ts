/** A value this version of the SDK may not know yet is still a string. */
export type Open<T extends string> = T | (string & {});
